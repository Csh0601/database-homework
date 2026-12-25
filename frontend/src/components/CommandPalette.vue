<script setup>
import { ref, computed, watch, nextTick, onBeforeUnmount } from 'vue'
import {
  Search,
  CornerDownLeft,
  Database,
  User,
  Users,
  Calendar,
  Receipt,
  Bell,
  BellRing,
  AlertTriangle,
  BarChart3,
  Megaphone,
  FileText,
  BookOpen,
  Award,
  Sparkles,
  Check,
  GraduationCap,
  LayoutDashboard,
  Loader2,
  X,
} from 'lucide-vue-next'
import api, { authState, setActiveClassContext, pushToast } from '../api/client'
import { debounce } from '../utils/format'
import { useCurrentUser } from '../composables/useCurrentUser'
import { useFocusTrap } from '../composables/useFocusTrap'
import { prefersReducedMotion, getCappedStaggerMs } from '../composables/useMotion'

const props = defineProps({
  open: { type: Boolean, default: false },
  activeModuleKey: { type: String, default: 'dashboard' },
  currentUser: { type: Object, default: null },
})

const emit = defineEmits(['close', 'navigate', 'select-record'])

const {
  resolvedUser,
  userRole,
  isStudent,
  isCommittee,
  isTeacher,
  myStudentId,
  myAccountNo,
  myDisplayName,
  myPositionName,
} = useCurrentUser(() => props.currentUser)

const teacherRoleType = computed(() =>
  String(resolvedUser.value?.teacher_role_type || resolvedUser.value?.role_type || props.currentUser?.teacher_role_type || '')
    .trim()
    .toUpperCase(),
)

const isCounselor = computed(() => {
  if (!isTeacher.value) return false
  if (teacherRoleType.value) return teacherRoleType.value === 'COUNSELOR'
  const pos = String(myPositionName.value || resolvedUser.value?.title || '').trim()
  return pos.includes('专职辅导员') || pos === '辅导员'
})

const isAdvisorOrHeadTeacher = computed(() => isTeacher.value && !isCounselor.value)

const identityScopeLabel = computed(() => {
  if (isStudent.value) return '学生视角'
  if (isCommittee.value) return '班委视角'
  return isCounselor.value ? '专职辅导员视角' : '导师·班主任视角'
})

const activeClassId = computed(() => {
  const raw = Number(
    authState.activeClassId ||
      resolvedUser.value?.active_class_id ||
      props.currentUser?.active_class_id ||
      resolvedUser.value?.class_id ||
      props.currentUser?.class_id ||
      1,
  )
  return Number.isFinite(raw) && raw > 0 ? raw : 1
})

const query = ref('')
const activeIndex = ref(0)
const dialogRef = ref(null)
const inputRef = ref(null)
const listRef = ref(null)

const remoteGroups = ref([])
const remoteTotalHits = ref(0)
const remoteLoading = ref(false)
const remoteQueriedText = ref('')

let activeAbort = null
let requestSeq = 0
let isUnmounted = false

useFocusTrap({
  activeRef: () => props.open,
  containerRef: dialogRef,
  onEscape: () => emit('close'),
})

const trySearchChips = computed(() =>
  isStudent.value
    ? [
        { label: '活动：致真楼导师交流', sample: '致真楼导师交流' },
        { label: '约球：羽毛球约球', sample: '羽毛球约球' },
        { label: '通知：期末考场通知', sample: '期末考场通知' },
        { label: '班费：个人报销', sample: '报销' },
      ]
    : [
        { label: '同学：顾景行', sample: '顾景行' },
        { label: '同学：许明川', sample: '许明川' },
        { label: '活动：致真楼导师交流', sample: '致真楼导师交流' },
        { label: '通知：期末考场通知', sample: '期末考场通知' },
        { label: '约球：羽毛球约球', sample: '羽毛球约球' },
      ],
)

const groupMetaList = computed(() => {
  const list = [{ key: 'common', label: '常用功能直达', hint: '按当前角色授权可见' }]
  if (isCommittee.value) {
    list.push({ key: 'committee', label: '班委事务快捷入口', hint: '班级组织与催办操作', roleAccent: true })
  }
  if (isTeacher.value) {
    list.push({ key: 'grade-switch', label: '跨年级工作台切换', hint: '回车即时切换班级上下文', roleAccent: true })
  }
  list.push(
    {
      key: 'try',
      label: isStudent.value
        ? '快捷检索示例 · 输入活动、约球或通知关键词'
        : '快捷检索示例 · 输入同学姓名、活动名或通知关键词',
      hint: '点击直接检索',
      zeroQueryOnly: true,
    },
    { key: 'modules', label: '更多业务模块', hint: '页面直达' },
  )
  return list
})

const REMOTE_DOMAIN_META = {
  students: { icon: User, tone: 'ink', fallbackView: 'dashboard', viewLabel: '总览' },
  activities: { icon: Calendar, tone: 'brass', fallbackView: 'activities', viewLabel: '活动' },
  finance: { icon: Receipt, tone: 'accent', fallbackView: 'finance', viewLabel: '班费' },
  notices: { icon: Bell, tone: 'muted', fallbackView: 'notices', viewLabel: '通知' },
  announcements: { icon: Megaphone, tone: 'muted', fallbackView: 'announcements', viewLabel: '公告' },
  leaves: { icon: FileText, tone: 'muted', fallbackView: 'leaves', viewLabel: '请假' },
}

const VIEW_LABELS_BY_ROLE = {
  STUDENT: {
    dashboard: '个人工作台',
    activities: '班级活动',
    finance: '班费申请',
    notices: '班级通知',
    leaves: '请假申请',
    voting: '评优投票',
    announcements: '公告与总结',
    chronicle: '个人档案与证明',
  },
  TEACHER: {
    dashboard: '督导总览',
    activities: '班级活动开展总览',
    finance: '经费预算与报销审批',
    notices: '班级通知',
    leaves: '请假审批台',
    voting: '评优资格审查与投票监控',
    announcements: '公告与总结',
    chronicle: '三届学生事务台账',
  },
  COMMITTEE: {
    dashboard: '班委工作台',
    activities: '活动组织',
    finance: '班费管理与收缴确认',
    notices: '通知督办',
    leaves: '请假申请',
    voting: '评优投票',
    announcements: '公告与复盘总结',
    chronicle: '班级年鉴',
  },
}

const viewLabelMap = computed(
  () => VIEW_LABELS_BY_ROLE[isStudent.value ? 'STUDENT' : isTeacher.value ? 'TEACHER' : 'COMMITTEE'],
)

const CLASS_STICKER_TAG = ['IE', 'EE'].join('') + '\\s*' + ['202', '401'].join('')
const STICKER_PAREN_RE = new RegExp(`[（(]\\s*${CLASS_STICKER_TAG}\\s*[)）]`, 'gi')
const STICKER_INLINE_RE = new RegExp(`\\b${CLASS_STICKER_TAG}\\b\\s*[·|/-]?\\s*`, 'gi')

function cleanDisplayText(raw) {
  if (!raw) return ''
  return String(raw).replace(STICKER_PAREN_RE, '').replace(STICKER_INLINE_RE, '').trim()
}

const TEACHER_GRADE_OPTIONS = [1, 2, 3].map((classId, idx) => {
  const gradeLabel = `${2024 + idx}级`
  return {
    classId,
    gradeLabel,
    title: `切换至 ${gradeLabel} IEEE荣誉班`,
    desc: `将当前督导工作台、审批列表与学生台账切换至 ${gradeLabel}人工智能（IEEE荣誉班）`,
  }
})

function switchTeacherGrade(classId, gradeLabel) {
  setActiveClassContext(classId)
  pushToast({
    type: 'info',
    title: `已切换至 ${gradeLabel} IEEE荣誉班`,
    message: `工作台上下文已同步至 ${gradeLabel}人工智能（IEEE荣誉班）`,
  })
}

function triggerInboxDrawer() {
  if (typeof document !== 'undefined') {
    const inboxBtn = document.querySelector('.masthead-inbox-btn')
    if (inboxBtn instanceof HTMLElement) {
      nextTick(() => inboxBtn.click())
      return
    }
  }
  emit('navigate', 'dashboard')
}

const navCmd = (id, group, key, title, desc, tone, icon, keywords, extra = {}) => ({
  id,
  group,
  key,
  title,
  desc,
  tone,
  icon,
  keywords,
  ...extra,
})

const commonTaskCommands = computed(() => {
  const personalInboxCmd = navCmd(
    'act-personal-inbox',
    'common',
    '',
    '查看我的个人待办与提醒',
    '打开站内待办与提醒中心，集中查看必读回执、待办审批与预警消息',
    'accent',
    BellRing,
    'daiban tixing tongzhi inbox notification todo 查看我的个人待办与提醒 个人待办 待办 提醒 通知中心 消息',
    {
      customBadge: '站内提醒',
      customBadgeTone: 'accent',
      run: () => triggerInboxDrawer(),
    },
  )

  const mentorMentoringCmd = navCmd(
    'nav-mentor-mentoring',
    'common',
    'dashboard',
    '预约学业导师约谈 / 科研指导记录',
    '前往工作台，预约学业导师一对一约谈或查阅个人科研指导记录',
    'ink',
    GraduationCap,
    'daoshi yuetan keyan zhidao mentor mentoring office hour 预约学业导师约谈 科研指导记录 学业导师 导师约谈 科研 指导 工作台',
    {
      customBadge: '学业指导',
      customBadgeTone: 'role',
      navContext: { section: 'mentor' },
    },
  )

  const financeOlapCmd = navCmd(
    'nav-finance-olap',
    'common',
    'finance',
    '月度财务决算汇总 (OLAP ROLLUP)',
    '直达班费月度决算汇总视图，按月与预算科目多维上卷核查收支数据',
    'brass',
    BarChart3,
    'caiwu juesuan huizong olap rollup finance banfei yuedu 月度财务决算汇总 财务 决算 汇总 班费 统计 报表',
    {
      customBadge: '多维汇总',
      customBadgeTone: 'role',
      navContext: { tab: 'olap' },
    },
  )

  if (isTeacher.value) {
    const items = [personalInboxCmd]
    if (isAdvisorOrHeadTeacher.value) {
      items.push(
        navCmd(
          'nav-advisor-mentees',
          'common',
          'dashboard',
          '查看我指导的跨三届学生',
          '前往督导工作台，查阅本人指导的 2024—2026 级学生名录与培养动态',
          'accent',
          Users,
          'zhidao xuesheng mentee 查看我指导的跨三届学生 跨三届 指导学生 导师 工作台 总览',
          {
            featured: true,
            customBadge: props.activeModuleKey === 'dashboard' ? '当前工作台' : '导师直达',
            customBadgeTone: props.activeModuleKey === 'dashboard' ? 'current' : 'role',
          },
        ),
      )
    }
    items.push(
      navCmd(
        'nav-leaves-overdue',
        'common',
        'leaves',
        '查看逾期未销假预警',
        '直达请假审批台并筛选已超期尚未办理销假手续的预警记录',
        'accent',
        AlertTriangle,
        'yuqi weixiaojia yujing overdue leave qingjia xiaojia 查看逾期未销假预警 逾期 未销假 销假 预警 请假审批',
        {
          featured: true,
          customBadge: '预警直达',
          customBadgeTone: 'accent',
          navContext: { overdueOnly: true },
        },
      ),
      financeOlapCmd,
      navCmd('nav-leaves', 'common', 'leaves', '请假审批台', '审阅并批复班级学生提交的病假、事假与竞赛公假申请', 'ink', FileText, 'qj qingjia leaves approval shenpi 请假 请假审批台 审批 销假'),
      navCmd('nav-finance', 'common', 'finance', '经费预算与报销审批', '审批班级专项预算草案与报销单据，核查班费账户收支与余额', 'accent', Receipt, 'bf banfei finance budget claim approval yusuan baoxiao shenpi 经费预算与报销审批 预算 报销 审批'),
      navCmd('nav-voting', 'common', 'voting', '评优资格审查与投票监控', '审查候选人参评资格、管理评优项目与实时监控投票进度', 'brass', Award, 'py pingyou voting award qualification 评优资格审查与投票监控 评优 资格审查 投票监控'),
      navCmd('nav-chronicle', 'common', 'chronicle', '三届学生事务台账', '跨年级查阅 2024—2026 级学生事务台账、成长档案与实践成绩单', 'ink', BookOpen, 'tz taizhang chronicle dossier chengjidan 三届学生事务台账 学生台账 档案 年鉴 成绩单'),
      navCmd('nav-activities', 'common', 'activities', '班级活动开展总览', '查阅各年级班级活动开展情况、到场统计与考勤结算记录', 'brass', Calendar, 'hd huodong activities rili 活动 出勤 日程'),
    )
    return items
  }

  if (isStudent.value) {
    return [
      personalInboxCmd,
      mentorMentoringCmd,
      navCmd('nav-dashboard', 'common', 'dashboard', '个人工作台', '查看个人待办事项、必读提醒与近期课程日程表', 'ink', LayoutDashboard, 'gz gr gzt dashboard workbench home shouye 个人工作台 工作台 首页 待办 日程'),
      navCmd('nav-activities', 'common', 'activities', '班级活动', '在线报名近期班级活动、参与现场签到与导出个人日程', 'brass', Calendar, 'hd huodong activities signup checkin baoming qiandao rili 班级活动 活动 报名 签到 日历'),
      navCmd('nav-finance', 'common', 'finance', '班费申请', '缴纳本人学期班费，或提交个人参与班级活动的报销申请', 'accent', Receipt, 'bf banfei finance fee baoxiao shenqing jiaofei 班费 班费申请 缴费 报销 申请'),
      navCmd('nav-notices', 'common', 'notices', '班级通知', '查看班级通知并完成已读回执确认，及时掌握近期必读事项', 'accent', Bell, 'tz tongzhi notices mandatory read bidu huizhi queren 班级通知 通知 必读 回执 确认 已读'),
      navCmd('nav-leaves', 'common', 'leaves', '请假申请', '在线填写个人请假事由与起止时间，跟进办理进度并按时办理销假', 'ink', FileText, 'qj qingjia leaves shenqing jiatiao 请假 请假申请 假条 申请 销假'),
    ]
  }

  return [
    personalInboxCmd,
    mentorMentoringCmd,
    financeOlapCmd,
    navCmd('nav-activities', 'common', 'activities', '活动组织', '统筹班级活动发布、开启现场签到、结算活动出勤与导出日程', 'brass', Calendar, 'hd huodong zuzhi activities signup checkin baoming qiandao rili 活动组织 活动 报名 签到 日历'),
    navCmd('nav-finance', 'common', 'finance', '班费管理与收缴确认', '核对学期班费收缴确认进度，查阅收支明细、专项预算编制与报销单据', 'accent', Receipt, 'bf banfei finance budget expense fee shoujiao queren yusuan baoxiao piaoju 班费 班费管理与收缴确认 班费管理 收缴 确认 预算 报销 票据'),
    navCmd('nav-notices', 'common', 'notices', '通知督办', '发布班级通知并督办必读回执确认，及时跟进未读同学名单', 'accent', Bell, 'tz tongzhi duban notices mandatory read bidu huizhi queren 通知督办 通知 必读 回执 确认 已读'),
    navCmd('nav-leaves', 'common', 'leaves', '请假申请', '在线填写本人请假事由与起止时间，跟进办理结果并按时办理销假', 'ink', FileText, 'qj qingjia leaves jiatiao 请假 请假申请 假条 申请 销假'),
    navCmd('nav-chronicle', 'common', 'chronicle', '班级年鉴', '浏览学期月度大事记、本班同学成长档案与官方实践成绩单', 'brass', BookOpen, 'nj nianjian chronicle dangan dossier timeline chengjidan 班级年鉴 年鉴 档案 成长 成绩单'),
  ]
})

const committeeQuickCommands = computed(() => {
  if (!isCommittee.value) return []
  return [
    navCmd(
      'act-urge-workbench',
      'committee',
      'dashboard',
      '前往班委一键催办',
      '进入班委工作台，一键催办必读通知未读与学期班费待缴同学',
      'accent',
      Bell,
      'cuiban yijian 前往班委一键催办 一键催办 催办 通知催办 缴费催办 班委工作台',
      {
        featured: true,
        customBadge: props.activeModuleKey === 'dashboard' ? '当前工作台' : '一键催办',
        customBadgeTone: props.activeModuleKey === 'dashboard' ? 'current' : 'accent',
      },
    ),
    navCmd('act-publish-activity', 'committee', 'activities', '发布活动', '发起致真楼导师交流、文体约球或班团主题活动并设置人数上限', 'brass', Calendar, 'fabu huodong 发布活动 新建活动 活动发布 活动组织'),
    navCmd('act-open-checkin', 'committee', 'activities', '开启签到', '为当前进行中的班级活动开启限时签到口令并记录到场名单', 'ink', Sparkles, 'kaiqi qiandao 开启签到 签到口令 考勤'),
    navCmd('act-create-budget', 'committee', 'finance', '编制预算', '填写班级活动或日常事务专项预算草案并提交指导教师审核', 'accent', Receipt, 'bianzhi yusuan 编制预算 专项预算 班费预算'),
    navCmd('act-publish-notice', 'committee', 'notices', '发布通知', '面向全班发布普通或必读确认通知，追踪已读回执完成进度', 'accent', Bell, 'fabu tongzhi 发布通知 必读通知 回执督办'),
    navCmd('act-student-ledger', 'committee', 'chronicle', '学生台账', '查看本班学生事务台账、活动参与记录与班级荣誉档案', 'ink', Users, 'xuesheng taizhang 学生台账 同学档案 名录'),
  ]
})

const teacherGradeCommands = computed(() => {
  if (!isTeacher.value) return []
  return TEACHER_GRADE_OPTIONS.map((opt) => {
    const isCurrent = activeClassId.value === opt.classId
    return {
      id: `grade-switch-${opt.classId}`,
      group: 'grade-switch',
      title: opt.title,
      desc: opt.desc,
      tone: isCurrent ? 'accent' : 'ink',
      icon: GraduationCap,
      featured: false,
      badge: isCurrent ? '当前年级' : '即时切换',
      badgeTone: isCurrent ? 'current' : 'role',
      badgeCheck: isCurrent,
      keywords: `qiehuan nianji banji switch grade class ${opt.gradeLabel} IEEE 荣誉班 切换至 ${opt.gradeLabel} IEEE荣誉班`,
      run: () => switchTeacherGrade(opt.classId, opt.gradeLabel),
    }
  })
})

const trySearchCommands = computed(() => {
  const mkTry = (id, title, desc, tone, icon, sampleQuery) => ({
    id,
    group: 'try',
    title,
    desc,
    tone,
    icon,
    badge: '点击检索',
    badgeTone: 'try',
    sampleQuery,
    keywords: '',
  })
  const list = []
  if (!isStudent.value) {
    list.push(
      mkTry('try-student', '按同学姓名检索（示例：顾景行、许明川）', '输入同学姓名或学号，快速查找学生事务动态与成长档案', 'ink', User, '顾景行'),
    )
  }
  list.push(
    mkTry('try-activity', '按活动名称检索（示例：致真楼导师交流）', '输入活动关键词，快速定位报名详情、参与统计或签到入口', 'brass', Calendar, '致真楼导师交流'),
    mkTry('try-sports', '按文体约球检索（示例：羽毛球约球）', '输入约球或文体活动关键词，查看报名人数与时间地点安排', 'ink', Sparkles, '羽毛球约球'),
    mkTry('try-notice', '按通知关键词检索（示例：期末考场通知）', '输入通知标题或考务事项关键词，快速定位对应通知回执', 'accent', Bell, '期末考场通知'),
  )
  return list
})

const moreViewCommands = computed(() => {
  if (isTeacher.value) {
    return [
      navCmd('nav-dashboard', 'modules', 'dashboard', '督导总览', '查看跨年级待审事项、班级事务概览与近期教学日程', 'ink', LayoutDashboard, 'zl zonglan dudao dashboard overview home shouye 督导总览 首页 总览 日程 待办'),
      navCmd('nav-notices', 'modules', 'notices', '班级通知', '查阅班级重要通知发布记录与必读回执落实情况', 'accent', Bell, 'tz tongzhi notices bidu huizhi 通知 必读 回执'),
      navCmd('nav-announcements', 'modules', 'announcements', '公告与总结', '浏览班级置顶规章公示、荣誉喜报与近期重要安排', 'muted', Megaphone, 'gg gonggao zongjie announcements board zhiding 公告与总结 公告 总结 置顶 公示 喜报'),
    ]
  }
  if (isStudent.value) {
    return [
      navCmd('nav-voting', 'modules', 'voting', '评优投票', '了解候选同学参评事迹，参与匿名评优投票并凭回执码查验选票', 'brass', Award, 'py pingyou voting award election toupiao yanpiao 评优 投票 评优投票 评选 选票'),
      navCmd('nav-announcements', 'modules', 'announcements', '公告与总结', '浏览班级置顶规章公示、荣誉喜报与近期重要安排', 'muted', Megaphone, 'gg gonggao zongjie announcements board zhiding 公告与总结 公告 总结 置顶 公示 喜报'),
      navCmd('nav-chronicle', 'modules', 'chronicle', '个人档案与证明', '查看本人学期月度记录、成长档案与个人实践成绩单', 'brass', BookOpen, 'da dangan zhengming chronicle dossier chengjidan 个人档案与证明 个人档案 档案 证明 成长 成绩单'),
    ]
  }
  return [
    navCmd('nav-dashboard', 'modules', 'dashboard', '班委工作台', '查看班级事务概览、待办事项、学生事务记录与课程日程表', 'ink', LayoutDashboard, 'zl zonglan dashboard workbench overview home shouye 班委工作台 首页 总览 日程 待办'),
    navCmd('nav-voting', 'modules', 'voting', '评优投票', '了解候选同学参评事迹，参与匿名评优投票并凭回执码查验选票', 'brass', Award, 'py pingyou voting award election toupiao yanpiao 评优 投票 评优投票 评选 选票'),
    navCmd('nav-announcements', 'modules', 'announcements', '公告与复盘总结', '浏览班级置顶规章公示、荣誉喜报与活动复盘总结', 'muted', Megaphone, 'gg gonggao fupan zongjie announcements board zhiding 公告与复盘总结 公告 复盘 总结 置顶 公示 喜报'),
  ]
})

const allCommands = computed(() => {
  const bindNav = (item, fallbackBadge = '', fallbackTone = 'current') => {
    const isCurrentPage = Boolean(item.key && !item.navContext && item.key === props.activeModuleKey)
    return {
      ...item,
      badge: item.customBadge ?? (isCurrentPage ? '当前页面' : fallbackBadge),
      badgeTone: item.customBadgeTone ?? (isCurrentPage ? 'current' : fallbackTone),
      badgeCheck: Boolean(item.badgeCheck),
      run:
        typeof item.run === 'function'
          ? item.run
          : () => (item.navContext ? emit('navigate', item.key, item.navContext) : emit('navigate', item.key)),
    }
  }
  return [
    ...commonTaskCommands.value.map((item) => bindNav(item)),
    ...committeeQuickCommands.value.map((item) =>
      bindNav(item, '班委操作', 'role'),
    ),
    ...teacherGradeCommands.value,
    ...trySearchCommands.value,
    ...moreViewCommands.value.map((item) => bindNav(item)),
  ]
})

function matchesQuery(item, raw) {
  const q = raw.trim().toLowerCase()
  if (!q) return true
  if (item.sampleQuery) return false
  const haystack = `${item.title} ${item.desc} ${item.keywords || ''}`.toLowerCase()
  const keyWords = (item.keywords || '').toLowerCase().split(/\s+/).filter(Boolean)
  return q
    .split(/\s+/)
    .filter(Boolean)
    .every((tok) => {
      if (haystack.includes(tok)) return true
      return keyWords.some((w) => {
        let i = 0
        for (let j = 0; j < w.length && i < tok.length; j += 1) {
          if (w[j] === tok[i]) i += 1
        }
        return i === tok.length
      })
    })
}

function matchByStudentId(rec) {
  const recSid = rec?.student_id ?? rec?.applicant_id
  if (recSid === undefined || recSid === null || recSid === '') return null
  const myId = Number(myStudentId.value || 0)
  return myId > 0 && Number(recSid) === myId
}

function isOwnRecord(rec) {
  const byId = matchByStudentId(rec)
  if (byId !== null) return byId
  const blob = `${rec?.title || ''} ${rec?.subtitle || ''} ${rec?.meta || ''}`
  const myNo = String(myAccountNo.value || '').trim()
  if (myNo && blob.includes(myNo)) return true
  const myName = String(myDisplayName.value || '').trim()
  return Boolean(myName && myName !== '当前用户' && blob.includes(myName))
}

function isOwnLeaveRecord(rec) {
  const byId = matchByStudentId(rec)
  if (byId !== null) return byId
  const applicantMatch = String(rec?.meta || '').match(/申请人\s*([^\s·]+)/)
  if (applicantMatch) {
    const rawName = applicantMatch[1].trim()
    const myName = String(myDisplayName.value || '').trim()
    if (!myName || myName === '当前用户') return false
    if (rawName.includes('*')) {
      const prefix = rawName.replace(/\*+$/g, '')
      return prefix.length > 0 && myName.startsWith(prefix)
    }
    return rawName === myName
  }
  return isOwnRecord(rec)
}

function isStudentVisibleFinanceRecord(rec) {
  const idLower = String(rec?.id || '').toLowerCase()
  if (
    idLower.startsWith('budget-') ||
    rec?.record_type === 'budget' ||
    rec?.kind === 'budget' ||
    String(rec?.title || '').includes('[预算]')
  ) {
    return false
  }
  const byId = matchByStudentId(rec)
  if (byId !== null) return byId
  const recNo = String(rec?.student_no || rec?.applicant_no || '').trim()
  if (recNo) return Boolean(myAccountNo.value && recNo === String(myAccountNo.value).trim())
  const recName = String(rec?.applicant_name || '').trim()
  const myName = String(myDisplayName.value || '').trim()
  if (recName) return Boolean(myName && myName !== '当前用户' && recName === myName)
  return true
}

function normalizeRemoteGroups(payload) {
  const rawGroups = Array.isArray(payload?.groups) ? payload.groups : []
  const labels = viewLabelMap.value

  return rawGroups
    .filter((g) => g && Array.isArray(g.items) && g.items.length > 0)
    .map((g) => {
      const gKey = String(g.key || 'db')
      const meta = REMOTE_DOMAIN_META[gKey] || {
        icon: Database,
        tone: 'ink',
        fallbackView: 'dashboard',
        viewLabel: '总览',
      }

      let rawItems = g.items
      if (isStudent.value) {
        if (gKey === 'students') rawItems = g.items.filter(isOwnRecord)
        else if (gKey === 'leaves') rawItems = g.items.filter(isOwnLeaveRecord)
        else if (gKey === 'finance') rawItems = g.items.filter(isStudentVisibleFinanceRecord)
      } else if (isCommittee.value && gKey === 'leaves') {
        rawItems = g.items.filter(isOwnLeaveRecord)
      }

      let cleanGroupLabel = cleanDisplayText(g.label || gKey)
      if (isStudent.value) {
        if (gKey === 'finance') cleanGroupLabel = '班费申请'
        else if (gKey === 'students') cleanGroupLabel = '个人档案'
        else if (gKey === 'leaves') cleanGroupLabel = '请假申请'
      } else if (isTeacher.value) {
        if (gKey === 'finance') cleanGroupLabel = '经费预算与报销'
        else if (gKey === 'leaves') cleanGroupLabel = '请假审批（脱敏）'
      }

      return {
        key: `db-${gKey}`,
        label: `班级记录 · ${cleanGroupLabel}`,
        hint: `${rawItems.length} 条匹配`,
        isRemote: true,
        items: rawItems.map((rec, idx) => {
          const targetView =
            isStudent.value && gKey === 'students'
              ? 'chronicle'
              : labels[rec.target_view]
                ? rec.target_view
                : meta.fallbackView
          const cleanTitle = cleanDisplayText(rec.title) || '未命名记录'
          const cleanSubtitle = cleanDisplayText(rec.subtitle) || '点击前往对应页面查看详情'
          return {
            id: `db-${rec.id || `${gKey}-${idx}`}`,
            title: cleanTitle,
            desc: cleanSubtitle,
            metaTag: cleanDisplayText(rec.meta),
            tone: meta.tone,
            icon: meta.icon,
            badge: labels[targetView] || meta.viewLabel,
            badgeTone: 'db',
            run: () =>
              emit('select-record', {
                id: rec.id,
                title: cleanTitle,
                targetView,
                groupKey: gKey,
                groupLabel: cleanGroupLabel,
                studentId: rec.student_id ?? null,
                activityId: rec.activity_id ?? null,
              }),
          }
        }),
      }
    })
    .filter((g) => g.items.length > 0)
}

async function executeRemoteSearch(trimmed, seq) {
  if (isUnmounted || !props.open || seq !== requestSeq) return
  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null
  activeAbort = controller

  try {
    const res = await api.get('/kernel/search', {
      params: { q: trimmed, limit: 5 },
      ...(controller ? { signal: controller.signal } : {}),
    })
    if (isUnmounted || !props.open || seq !== requestSeq) return
    const normalized = normalizeRemoteGroups(res)
    remoteGroups.value = normalized
    const visibleCount = normalized.reduce((acc, g) => acc + g.items.length, 0)
    remoteTotalHits.value = isStudent.value ? visibleCount : Number(res?.total_hits ?? visibleCount)
    remoteQueriedText.value = trimmed
  } catch (err) {
    if (isUnmounted || seq !== requestSeq) return
    if (`${err?.name || ''} ${err?.data?.originalError || ''}`.includes('AbortError')) return
    remoteGroups.value = []
    remoteTotalHits.value = 0
    remoteQueriedText.value = trimmed
  } finally {
    if (activeAbort === controller) activeAbort = null
    if (!isUnmounted && seq === requestSeq) remoteLoading.value = false
  }
}

const debouncedRemoteFetch = debounce(executeRemoteSearch, 200)

function clearRemoteSearch({ resetResults = true } = {}) {
  debouncedRemoteFetch.cancel()
  if (activeAbort) {
    activeAbort.abort()
    activeAbort = null
  }
  requestSeq += 1
  remoteLoading.value = false
  if (resetResults) {
    remoteGroups.value = []
    remoteTotalHits.value = 0
    remoteQueriedText.value = ''
  }
}

function scheduleRemoteSearch(raw) {
  const trimmed = raw.trim()
  if (!trimmed || !props.open) {
    clearRemoteSearch({ resetResults: true })
    return
  }
  debouncedRemoteFetch.cancel()
  if (activeAbort) {
    activeAbort.abort()
    activeAbort = null
  }
  remoteLoading.value = true
  debouncedRemoteFetch(trimmed, ++requestSeq)
}

const isZeroQuery = computed(() => query.value.trim().length === 0)

function getCmdStaggerStyle(index) {
  return { '--stagger-delay': `${getCappedStaggerMs(index, 24, 200)}ms` }
}

const groupedResults = computed(() => {
  const trimmed = query.value.trim()
  const matchedStatic = allCommands.value.filter((item) => matchesQuery(item, query.value))
  let flatIdx = 0
  const sections = []

  if (trimmed && remoteGroups.value.length > 0) {
    for (const g of remoteGroups.value) {
      sections.push({
        ...g,
        items: g.items.map((item) => ({ ...item, flatIndex: flatIdx++ })),
      })
    }
  }

  for (const g of groupMetaList.value) {
    if (g.zeroQueryOnly && trimmed) continue
    const items = matchedStatic
      .filter((i) => i.group === g.key)
      .map((i) => ({ ...i, flatIndex: flatIdx++ }))
    if (items.length > 0) sections.push({ ...g, items })
  }

  return sections
})

const flatResults = computed(() => groupedResults.value.flatMap((g) => g.items))
const activeOptionId = computed(() => {
  const current = flatResults.value[activeIndex.value]
  return current ? `cmd-opt-${current.id}` : undefined
})

watch(query, (val) => {
  activeIndex.value = 0
  if (listRef.value) listRef.value.scrollTop = 0
  scheduleRemoteSearch(val)
})

watch(userRole, () => {
  clearRemoteSearch({ resetResults: true })
  if (props.open && query.value.trim()) scheduleRemoteSearch(query.value)
})

watch(flatResults, (list) => {
  if (activeIndex.value >= list.length) activeIndex.value = Math.max(0, list.length - 1)
})

function scrollActiveOptionIntoView({ instant = false } = {}) {
  nextTick(() => {
    const activeEl = listRef.value?.querySelector('[data-cmd-active="true"]')
    if (!activeEl || typeof activeEl.scrollIntoView !== 'function') return
    activeEl.scrollIntoView({
      block: 'nearest',
      behavior: instant || prefersReducedMotion() ? 'instant' : 'smooth',
    })
  })
}

function moveHighlight(delta, { instant = false } = {}) {
  const total = flatResults.value.length
  if (!total) return
  activeIndex.value = (activeIndex.value + delta + total) % total
  scrollActiveOptionIntoView({ instant })
}

function applySampleQuery(sample) {
  query.value = sample
  nextTick(() => inputRef.value?.focus({ preventScroll: true }))
}

function resetSearchQuery() {
  query.value = ''
  nextTick(() => inputRef.value?.focus({ preventScroll: true }))
}

function executeItem(item) {
  if (!item) return
  if (item.sampleQuery) {
    applySampleQuery(item.sampleQuery)
    return
  }
  const activeEl = typeof document !== 'undefined' ? document.activeElement : null
  if (activeEl instanceof HTMLElement && dialogRef.value?.contains(activeEl)) {
    activeEl.blur()
  } else {
    inputRef.value?.blur()
  }
  emit('close')
  item.run()
}

function onDialogKeydown(e) {
  if (!props.open) return
  const container = dialogRef.value
  const active = typeof document !== 'undefined' ? document.activeElement : null
  const activeModal = active instanceof Element ? active.closest('[aria-modal="true"]') : null
  if (activeModal && container && activeModal !== container) return

  if (e.key === 'ArrowDown') {
    e.preventDefault()
    moveHighlight(1, { instant: Boolean(e.repeat) })
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    moveHighlight(-1, { instant: Boolean(e.repeat) })
  } else if (
    e.key === 'Enter' &&
    !e.isComposing &&
    !(
      e.target instanceof Element &&
      e.target.closest('.cmd-esc-btn, .cmd-clear-btn, .cmd-try-chip, .cmd-reset-btn')
    )
  ) {
    e.preventDefault()
    executeItem(flatResults.value[activeIndex.value])
  }
}

watch(
  () => props.open,
  async (val) => {
    if (val) {
      if (typeof window !== 'undefined') window.addEventListener('keydown', onDialogKeydown)
      clearRemoteSearch({ resetResults: true })
      query.value = ''
      activeIndex.value = 0
      await nextTick()
      if (props.open) {
        if (listRef.value) listRef.value.scrollTop = 0
        inputRef.value?.focus({ preventScroll: true })
      }
    } else {
      clearRemoteSearch({ resetResults: true })
      if (typeof window !== 'undefined') window.removeEventListener('keydown', onDialogKeydown)
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  isUnmounted = true
  clearRemoteSearch({ resetResults: false })
  if (typeof window !== 'undefined') window.removeEventListener('keydown', onDialogKeydown)
})
</script>

<template>
  <Teleport to="body">
    <Transition name="cmd-fade">
      <div v-if="open" class="cmd-overlay" @mousedown.self="emit('close')">
        <div
          ref="dialogRef"
          class="cmd-dialog"
          role="dialog"
          aria-modal="true"
          aria-label="全站搜索与常用功能引导"
          tabindex="-1"
        >
          <div class="cmd-header" :class="{ 'is-loading': remoteLoading }">
            <Search
              :size="17"
              :stroke-width="2.1"
              class="cmd-search-icon"
              :class="{ 'has-query': query.length > 0 }"
              aria-hidden="true"
            />
            <input
              ref="inputRef"
              v-model="query"
              type="text"
              class="cmd-input"
              :placeholder="
                isStudent
                  ? '输入活动名称、约球或通知关键词（如 致真楼导师交流、期末考场通知）…'
                  : '输入同学姓名（如 顾景行、许明川）、活动、通知或班费关键词…'
              "
              autocomplete="off"
              spellcheck="false"
              :aria-label="
                isStudent
                  ? '输入活动名称、通知、公告或个人申请关键词'
                  : '输入同学姓名、活动名、通知或班费关键词'
              "
              role="combobox"
              aria-expanded="true"
              aria-controls="cmd-palette-listbox"
              :aria-activedescendant="activeOptionId"
            />
            <span v-if="remoteLoading" class="cmd-live-pill" aria-live="polite">
              <Loader2 :size="12" class="is-spinning" aria-hidden="true" />
              <span>检索中</span>
            </span>
            <button
              v-if="query.length > 0"
              type="button"
              class="cmd-clear-btn"
              aria-label="清空搜索词"
              title="清空搜索词"
              @click="resetSearchQuery"
            >
              <X :size="13" :stroke-width="2.2" aria-hidden="true" />
              <span>清空</span>
            </button>
            <button
              type="button"
              class="cmd-esc-btn"
              aria-label="关闭搜索窗口 (Esc)"
              title="关闭搜索窗口 (Esc)"
              @click="emit('close')"
            >
              <kbd class="cmd-esc-kbd" translate="no">ESC</kbd>
              <span>关闭</span>
            </button>
            <div class="cmd-scan-rail" :class="{ 'is-scanning': remoteLoading }" aria-hidden="true">
              <span class="cmd-scan-beam"></span>
            </div>
          </div>

          <div v-if="isZeroQuery" class="cmd-welcome-strip">
            <div class="cmd-welcome-text">
              <span class="cmd-welcome-tag">{{ identityScopeLabel }}</span>
              <span class="cmd-welcome-copy">
                {{
                  isStudent
                    ? '输入活动名称、通知、公告或班费关键词，或点击下方示例快速检索：'
                    : '输入同学姓名、活动名、通知或班费关键词，或点击下方示例快速检索：'
                }}
              </span>
            </div>
            <div class="cmd-try-chips" role="group" aria-label="快捷检索示例">
              <button
                v-for="chip in trySearchChips"
                :key="chip.sample"
                type="button"
                class="cmd-try-chip"
                :title="`点击检索：${chip.sample}`"
                @click="applySampleQuery(chip.sample)"
              >
                {{ chip.label }}
              </button>
            </div>
          </div>

          <div
            ref="listRef"
            id="cmd-palette-listbox"
            class="cmd-body"
            role="listbox"
            aria-label="常用功能引导与搜索结果"
          >
            <template v-if="groupedResults.length > 0">
              <section v-for="group in groupedResults" :key="group.key" class="cmd-group">
                <div
                  class="cmd-group-head"
                  :class="{ 'is-remote': group.isRemote, 'is-role-group': group.roleAccent }"
                >
                  <span class="cmd-group-title">
                    <span class="cmd-group-marker" aria-hidden="true"></span>
                    <span>{{ group.label }}</span>
                  </span>
                  <span class="cmd-group-hint tabular-nums">{{ group.hint }}</span>
                </div>
                <button
                  v-for="item in group.items"
                  :id="`cmd-opt-${item.id}`"
                  :key="item.id"
                  type="button"
                  role="option"
                  class="cmd-item cmd-item-stagger"
                  :class="{
                    'is-active': item.flatIndex === activeIndex,
                    'is-featured': item.featured,
                  }"
                  :style="getCmdStaggerStyle(item.flatIndex)"
                  :data-cmd-active="item.flatIndex === activeIndex ? 'true' : 'false'"
                  :aria-selected="item.flatIndex === activeIndex"
                  @mouseenter="activeIndex = item.flatIndex"
                  @focus="activeIndex = item.flatIndex"
                  @click="executeItem(item)"
                >
                  <span
                    class="cmd-item-icon"
                    :class="item.tone ? `is-${item.tone}` : ''"
                    aria-hidden="true"
                  >
                    <component :is="item.icon" :size="14" :stroke-width="2" />
                  </span>
                  <span class="cmd-item-main">
                    <span class="cmd-item-top">
                      <span class="cmd-item-title truncate" :title="item.title">{{ item.title }}</span>
                      <span
                        v-if="item.metaTag"
                        class="cmd-meta-tag truncate tabular-nums"
                        :class="item.tone ? `is-${item.tone}` : ''"
                        :title="item.metaTag"
                      >
                        {{ item.metaTag }}
                      </span>
                    </span>
                    <span class="cmd-item-desc truncate" :title="item.desc">{{ item.desc }}</span>
                  </span>
                  <span class="cmd-item-right">
                    <span v-if="item.badge" class="cmd-badge tabular-nums" :class="`is-${item.badgeTone}`">
                      <Check v-if="item.badgeCheck" :size="11" :stroke-width="2.5" aria-hidden="true" />
                      <span>{{ item.badge }}</span>
                    </span>
                    <span class="cmd-enter-cap" aria-hidden="true">
                      <CornerDownLeft :size="12" :stroke-width="2.2" />
                    </span>
                  </span>
                </button>
              </section>
            </template>

            <div v-else-if="remoteLoading" class="cmd-empty" role="status">
              <span class="cmd-empty-icon is-loading" aria-hidden="true">
                <Loader2 :size="18" :stroke-width="2" class="is-spinning" />
              </span>
              <p class="cmd-empty-title">正在查找与「{{ query.trim() }}」相关的记录…</p>
              <p class="cmd-empty-hint">
                {{
                  isStudent
                    ? '正在检索活动、通知、公告、本人请假与班费申请记录'
                    : '正在检索同学、活动、通知、请假与班费管理记录'
                }}
              </p>
            </div>

            <div v-else class="cmd-empty" role="status">
              <span class="cmd-empty-icon" aria-hidden="true">
                <Search :size="18" :stroke-width="1.9" />
              </span>
              <p class="cmd-empty-title">暂时没有找到与「{{ query }}」相关的内容</p>
              <p class="cmd-empty-hint">
                {{
                  isStudent
                    ? '试试输入「致真楼导师交流」「羽毛球约球」「期末考场通知」，或「班费申请」「个人档案与证明」'
                    : isTeacher
                      ? '试试输入同学姓名（如顾景行、许明川）、活动名（如致真楼导师交流），或「切换至 2025级 IEEE荣誉班」「请假审批台」'
                      : '试试输入同学姓名（如顾景行、许明川）、活动名（如致真楼导师交流），或「前往班委一键催办」「班费管理与收缴确认」'
                }}
              </p>
              <div class="cmd-empty-suggestions" role="group" aria-label="推荐检索示例">
                <span class="cmd-empty-suggest-label">快速尝试</span>
                <div class="cmd-empty-chips">
                  <button
                    v-for="chip in trySearchChips"
                    :key="`empty-${chip.sample}`"
                    type="button"
                    class="cmd-try-chip"
                    :title="`点击检索：${chip.sample}`"
                    @click="applySampleQuery(chip.sample)"
                  >
                    {{ chip.label }}
                  </button>
                </div>
              </div>
              <div class="cmd-empty-actions">
                <button type="button" class="cmd-reset-btn" @click="resetSearchQuery">
                  清空搜索词，返回常用功能引导
                </button>
              </div>
            </div>
          </div>

          <footer class="cmd-footer">
            <div class="cmd-keys">
              <span class="cmd-key-hint">
                <span class="cmd-kbd-pair">
                  <kbd class="cmd-kbd" translate="no">↑</kbd>
                  <kbd class="cmd-kbd" translate="no">↓</kbd>
                </span>
                <span>选择</span>
              </span>
              <span class="cmd-key-hint">
                <kbd class="cmd-kbd" translate="no">↵</kbd>
                <span>确认</span>
              </span>
              <span class="cmd-key-hint">
                <kbd class="cmd-kbd" translate="no">ESC</kbd>
                <span>关闭</span>
              </span>
            </div>
            <span class="cmd-count tabular-nums">
              <template v-if="!isZeroQuery && remoteQueriedText === query.trim() && remoteTotalHits > 0">
                找到 {{ remoteTotalHits }} 条班级记录 · 共 {{ flatResults.length }} 项
              </template>
              <template v-else-if="!isZeroQuery">
                匹配 {{ flatResults.length }} 项结果
              </template>
              <template v-else>
                {{ isStudent ? '支持检索活动、通知、班费申请与常用功能' : '支持检索姓名、活动、通知与常用功能' }}
              </template>
            </span>
          </footer>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.cmd-overlay {
  position: fixed;
  inset: 0;
  z-index: 150;
  background-color: rgba(14, 24, 40, 0.44);
  background-image: radial-gradient(
    circle at 50% 16%,
    rgba(24, 47, 83, 0.16) 0%,
    rgba(11, 19, 32, 0.56) 100%
  );
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding: min(10vh, 80px) 16px 24px;
  overscroll-behavior: contain;
}

.cmd-dialog {
  width: 100%;
  max-width: 656px;
  max-height: min(620px, calc(100dvh - 104px));
  background-color: rgba(255, 255, 255, 0.96);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  border: 1px solid rgba(20, 28, 38, 0.20);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.78),
    0 0 0 1px rgba(18, 33, 56, 0.06),
    0 14px 32px -6px rgba(14, 24, 40, 0.22),
    0 30px 68px -12px rgba(14, 24, 40, 0.30);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  overscroll-behavior: contain;
}

.cmd-dialog:focus {
  outline: none;
}

.cmd-header {
  position: relative;
  height: 56px;
  padding: 0 16px;
  background-color: var(--tech-blue);
  background-image:
    radial-gradient(circle at 14% 0%, rgba(207, 175, 112, 0.14) 0%, transparent 52%),
    linear-gradient(180deg, #1A3359 0%, #132544 100%);
  color: var(--ink-on-brand);
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
  transition: box-shadow 150ms var(--ease-snap);
}

.cmd-header:focus-within {
  box-shadow: inset 0 -2px 12px rgba(207, 175, 112, 0.14);
}

.cmd-scan-rail {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 2px;
  background-color: var(--accent);
  overflow: hidden;
  pointer-events: none;
}

.cmd-scan-beam {
  position: absolute;
  top: 0;
  left: 0;
  width: 44%;
  height: 100%;
  background-image: linear-gradient(
    90deg,
    rgba(122, 12, 53, 0) 0%,
    var(--accent-bright) 24%,
    var(--brass-bright) 52%,
    #F6E9CB 68%,
    var(--accent-bright) 88%,
    rgba(122, 12, 53, 0) 100%
  );
  opacity: 0;
  transform: translate3d(-100%, 0, 0);
  transition: opacity 150ms var(--ease-snap);
}

.cmd-scan-rail.is-scanning .cmd-scan-beam {
  opacity: 1;
  animation: cmd-scan-sweep 1.2s cubic-bezier(0.4, 0, 0.2, 1) infinite;
}

@keyframes cmd-scan-sweep {
  0% {
    transform: translate3d(-100%, 0, 0);
  }
  100% {
    transform: translate3d(260%, 0, 0);
  }
}

.cmd-search-icon {
  color: #B4C2D4;
  flex-shrink: 0;
  transition:
    color 150ms var(--ease-snap),
    transform 150ms var(--ease-out-expo);
}

.cmd-search-icon.has-query {
  color: var(--brass-bright);
  transform: scale(1.05);
}

.cmd-input {
  flex: 1;
  min-width: 0;
  height: 100%;
  background: transparent;
  border: none;
  color: #FFFFFF;
  font-size: 14.5px;
  font-weight: 500;
  outline: none;
}

.cmd-input:focus-visible {
  outline: none;
}

.cmd-input::placeholder {
  color: #A9B8CB;
}

.cmd-live-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  border: 1px solid rgba(207, 175, 112, 0.45);
  background-color: rgba(207, 175, 112, 0.14);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14);
  color: #F5E7C8;
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

.cmd-clear-btn,
.cmd-esc-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: 28px;
  padding: 0 9px;
  border: 1px solid rgba(255, 255, 255, 0.22);
  background-color: rgba(255, 255, 255, 0.08);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12);
  color: #E6EDF6;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  flex-shrink: 0;
  white-space: nowrap;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap),
    color 140ms var(--ease-snap),
    transform 120ms var(--ease-snap);
}

.cmd-esc-btn {
  padding: 0 8px 0 6px;
}

.cmd-esc-kbd {
  height: 18px;
  padding: 0 5px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid rgba(255, 255, 255, 0.24);
  border-bottom: 2px solid rgba(8, 16, 30, 0.62);
  background-color: rgba(255, 255, 255, 0.11);
  background-image: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.18) 0%,
    rgba(255, 255, 255, 0.04) 100%
  );
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.28);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1;
  letter-spacing: 0.02em;
  color: #F4F7FB;
}

.cmd-clear-btn:hover {
  background-color: rgba(255, 255, 255, 0.18);
  border-color: rgba(255, 255, 255, 0.44);
  color: #FFFFFF;
}

.cmd-esc-btn:hover {
  background-color: var(--accent);
  border-color: var(--brass-bright);
  color: #FFFFFF;
}

.cmd-esc-btn:hover .cmd-esc-kbd {
  border-color: rgba(255, 255, 255, 0.36);
  border-bottom-color: rgba(58, 5, 24, 0.72);
  background-color: rgba(255, 255, 255, 0.16);
}

.cmd-clear-btn:active,
.cmd-esc-btn:active {
  transform: translate3d(0, 1px, 0);
}

.cmd-clear-btn:focus-visible,
.cmd-esc-btn:focus-visible {
  outline: 2px solid var(--brass-bright);
  outline-offset: 2px;
}

.cmd-welcome-strip {
  padding: 10px 16px;
  background-color: var(--bg-subtle);
  border-bottom: 1px solid var(--border-default);
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex-shrink: 0;
}

.cmd-welcome-text {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.cmd-welcome-tag {
  padding: 2px 7px;
  background-color: var(--tech-blue);
  color: var(--ink-on-brand);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.02em;
  white-space: nowrap;
}

.cmd-welcome-copy {
  font-size: 12px;
  color: var(--ink-secondary);
  line-height: 1.4;
}

.cmd-try-chips {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.cmd-try-chip {
  height: 26px;
  padding: 0 9px;
  border: 1px solid var(--tech-blue-border);
  border-bottom-color: rgba(24, 47, 83, 0.28);
  background-color: var(--surface-card);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.9),
    0 1px 2px rgba(18, 33, 56, 0.05);
  color: var(--tech-blue);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap),
    color 140ms var(--ease-snap),
    box-shadow 140ms var(--ease-snap),
    transform 140ms var(--ease-out-expo);
}

.cmd-try-chip:hover {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  box-shadow: 0 3px 8px -2px rgba(24, 47, 83, 0.24);
  color: var(--ink-on-brand);
  transform: translate3d(0, -1px, 0);
}

.cmd-try-chip:active {
  transform: translate3d(0, 0, 0);
}

.cmd-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  scroll-padding-block: 6px;
  background-color: var(--surface-card);
}

.cmd-group + .cmd-group {
  border-top: 1px solid var(--border-default);
}

.cmd-group-head {
  padding: 8px 16px 7px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  background-color: var(--bg-subtle);
  border-bottom: 1px solid var(--border-subtle);
}

.cmd-group-head.is-remote {
  background-color: var(--tech-blue-soft);
  background-image: linear-gradient(
    90deg,
    rgba(24, 47, 83, 0.085) 0%,
    rgba(24, 47, 83, 0.025) 100%
  );
  border-top: 1px solid var(--tech-blue-border);
  border-bottom-color: var(--tech-blue-border);
}

.cmd-group-head.is-remote .cmd-group-title {
  color: var(--tech-blue);
}

.cmd-group-head.is-remote .cmd-group-marker {
  background-color: var(--tech-blue);
  box-shadow: 0 0 0 2px rgba(24, 47, 83, 0.14);
}

.cmd-group-head.is-remote .cmd-group-hint {
  color: var(--accent);
  font-weight: 700;
}

.cmd-group-head.is-role-group {
  background-color: var(--accent-soft);
  background-image: linear-gradient(
    90deg,
    rgba(122, 12, 53, 0.08) 0%,
    rgba(207, 175, 112, 0.05) 100%
  );
  border-top: 1px solid var(--accent-border);
  border-bottom-color: var(--accent-border);
}

.cmd-group-head.is-role-group .cmd-group-title {
  color: var(--accent);
}

.cmd-group-head.is-role-group .cmd-group-marker {
  background-color: var(--accent);
  box-shadow: 0 0 0 2px rgba(122, 12, 53, 0.14);
}

.cmd-group-title {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.03em;
  color: var(--ink-secondary);
}

.cmd-group-marker {
  width: 5px;
  height: 5px;
  background-color: var(--ink-muted);
  flex-shrink: 0;
}

.cmd-group-hint {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
}

@keyframes cmdItemReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 6px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}

.cmd-item-stagger {
  animation: cmdItemReveal 220ms var(--ease-out-expo) backwards;
  animation-delay: var(--stagger-delay, 0ms);
}

.cmd-item {
  position: relative;
  width: 100%;
  padding: 10px 16px;
  display: flex;
  align-items: center;
  gap: 12px;
  text-align: left;
  cursor: pointer;
  background-color: var(--surface-card);
  transition:
    background-color 140ms var(--ease-snap),
    box-shadow 160ms var(--ease-out-expo);
}

.cmd-item::before {
  content: '';
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  width: 2px;
  background: linear-gradient(180deg, var(--accent) 0%, var(--accent-bright) 58%, var(--brass-bright) 100%);
  transform: scaleY(0);
  transform-origin: center;
  opacity: 0;
  pointer-events: none;
  transition:
    transform 190ms var(--ease-out-expo),
    opacity 140ms var(--ease-snap);
}

.cmd-item + .cmd-item {
  border-top: 1px solid var(--border-subtle);
}

.cmd-item.is-featured {
  background-color: var(--accent-soft);
}

.cmd-item.is-active {
  background-color: var(--surface-selected);
  background-image: linear-gradient(
    90deg,
    rgba(122, 12, 53, 0.09) 0%,
    rgba(122, 12, 53, 0.03) 64%,
    rgba(207, 175, 112, 0.06) 100%
  );
  box-shadow:
    inset 0 1px 0 rgba(122, 12, 53, 0.28),
    inset 0 -1px 0 rgba(122, 12, 53, 0.24),
    0 2px 8px -2px rgba(122, 12, 53, 0.10);
}

.cmd-item.is-active::before {
  transform: scaleY(1);
  opacity: 1;
}

.cmd-item.is-active:active {
  background-color: var(--accent-soft-hover);
}

.cmd-item:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}

.cmd-item-icon {
  width: 28px;
  height: 28px;
  border: 1px solid var(--border-default);
  background-color: var(--bg-subtle);
  color: var(--ink-primary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap),
    color 140ms var(--ease-snap),
    box-shadow 140ms var(--ease-snap),
    transform 150ms var(--ease-out-expo);
}

.cmd-item-icon.is-accent {
  color: var(--accent);
  border-color: var(--accent-border);
  background-color: var(--accent-soft);
}

.cmd-item-icon.is-brass {
  color: var(--brass);
  border-color: var(--brass-border);
  background-color: var(--brass-soft);
}

.cmd-item-icon.is-ink {
  color: var(--tech-blue);
  border-color: var(--tech-blue-border);
  background-color: var(--tech-blue-soft);
}

.cmd-item.is-active .cmd-item-icon {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.26),
    0 2px 8px -2px rgba(24, 47, 83, 0.34);
  color: #FFFFFF;
  transform: scale(1.04);
}

.cmd-item.is-active .cmd-item-icon.is-accent {
  background-color: var(--accent);
  border-color: var(--accent);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.26),
    0 2px 8px -2px rgba(122, 12, 53, 0.36);
  color: #FFFFFF;
}

.cmd-item.is-active .cmd-item-icon.is-brass {
  background-color: var(--brass);
  border-color: var(--brass);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.28),
    0 2px 8px -2px rgba(138, 106, 47, 0.36);
  color: #FFFFFF;
}

.cmd-item-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
  transition: transform 180ms var(--ease-out-expo);
}

.cmd-item.is-active .cmd-item-main {
  transform: translate3d(3px, 0, 0);
}

.cmd-item-top {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.cmd-item-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-primary);
  line-height: 1.35;
  transition: color 130ms var(--ease-snap);
}

.cmd-item.is-active .cmd-item-title {
  color: var(--accent-ink);
  font-weight: 700;
}

.cmd-item-desc {
  font-size: 12px;
  color: var(--ink-muted);
  line-height: 1.4;
  transition: color 130ms var(--ease-snap);
}

.cmd-item.is-active .cmd-item-desc {
  color: var(--ink-secondary);
}

.cmd-meta-tag {
  padding: 1px 6px;
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1.45;
  border: 1px solid var(--border-default);
  background-color: var(--bg-subtle);
  color: var(--ink-secondary);
  flex-shrink: 0;
  max-width: 180px;
}

.cmd-meta-tag.is-accent {
  background-color: var(--accent-soft);
  border-color: var(--accent-border);
  color: var(--accent);
}

.cmd-meta-tag.is-brass {
  background-color: var(--brass-soft);
  border-color: var(--brass-border);
  color: var(--brass);
}

.cmd-meta-tag.is-ink {
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue-border);
  color: var(--tech-blue);
}

.cmd-item-right {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.cmd-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 7px;
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1.4;
  white-space: nowrap;
}

.cmd-badge.is-current {
  background-color: var(--tech-blue);
  color: var(--ink-on-brand);
}

.cmd-badge.is-role {
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  color: var(--tech-blue);
}

.cmd-badge.is-accent {
  background-color: var(--accent);
  color: var(--ink-on-brand);
}

.cmd-badge.is-try {
  background-color: var(--surface-card);
  border: 1px solid var(--tech-blue-border);
  color: var(--tech-blue);
}

.cmd-badge.is-db {
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  color: var(--ink-primary);
}

.cmd-enter-cap {
  width: 24px;
  height: 22px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid rgba(122, 12, 53, 0.85);
  border-bottom: 2px solid #4A051E;
  background-color: var(--accent);
  background-image: linear-gradient(180deg, #911342 0%, var(--accent) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.30),
    0 1px 2px rgba(122, 12, 53, 0.22);
  color: #FFFFFF;
  flex-shrink: 0;
  opacity: 0;
  transform: translate3d(-4px, 0, 0) scale(0.94);
  pointer-events: none;
  transition:
    opacity 130ms var(--ease-snap),
    transform 150ms var(--ease-out-expo);
}

.cmd-item.is-active .cmd-enter-cap {
  opacity: 1;
  transform: translate3d(0, 0, 0) scale(1);
}

.cmd-item.is-active:active .cmd-enter-cap {
  transform: translate3d(0, 1px, 0) scale(0.98);
}

.cmd-empty {
  padding: 32px 24px 30px;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.cmd-empty-icon {
  width: 38px;
  height: 38px;
  margin-bottom: 2px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--border-default);
  background-color: var(--bg-subtle);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9);
  color: var(--ink-secondary);
}

.cmd-empty-icon.is-loading {
  border-color: var(--brass-border);
  background-color: var(--brass-soft);
  color: var(--brass);
}

.cmd-empty-title {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--ink-primary);
}

.cmd-empty-hint {
  margin: 0;
  max-width: 480px;
  font-size: 12.5px;
  color: var(--ink-muted);
  line-height: 1.55;
}

.cmd-empty-suggestions {
  width: 100%;
  max-width: 520px;
  margin-top: 8px;
  padding: 10px 12px;
  border: 1px solid var(--border-subtle);
  background-color: var(--bg-subtle);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.cmd-empty-suggest-label {
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: var(--ink-secondary);
}

.cmd-empty-chips {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  flex-wrap: wrap;
}

.cmd-empty-actions {
  margin-top: 6px;
  display: flex;
  justify-content: center;
}

.cmd-reset-btn {
  height: 32px;
  padding: 0 14px;
  border: 1px solid var(--tech-blue);
  border-bottom: 2px solid var(--tech-blue-hover);
  background-color: var(--tech-blue-soft);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8);
  color: var(--tech-blue);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-snap),
    color 140ms var(--ease-snap),
    transform 120ms var(--ease-snap);
}

.cmd-reset-btn:hover {
  background-color: var(--tech-blue);
  color: var(--ink-on-brand);
}

.cmd-reset-btn:active {
  transform: translate3d(0, 1px, 0);
}

.cmd-footer {
  height: 40px;
  padding: 0 16px;
  border-top: 1px solid var(--border-default);
  background-color: var(--bg-subtle);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.7);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-shrink: 0;
}

.cmd-keys {
  display: inline-flex;
  align-items: center;
  gap: 14px;
}

.cmd-key-hint {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  color: var(--ink-secondary);
}

.cmd-kbd-pair {
  display: inline-flex;
  align-items: center;
  gap: 3px;
}

.cmd-kbd {
  min-width: 22px;
  height: 20px;
  padding: 0 5px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid rgba(20, 28, 38, 0.20);
  border-bottom: 2px solid rgba(20, 28, 38, 0.32);
  background-color: var(--surface-card);
  background-image: linear-gradient(180deg, #FFFFFF 0%, #F1F3F6 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.96),
    0 1px 1px rgba(20, 28, 38, 0.07);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1;
  color: var(--ink-primary);
}

.cmd-count {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.cmd-fade-enter-active {
  transition: opacity 180ms var(--ease-out-expo);
}

.cmd-fade-leave-active {
  transition: opacity 140ms var(--ease-in-fast);
}

.cmd-fade-enter-active .cmd-dialog {
  transition:
    transform 220ms var(--ease-out-expo),
    opacity 180ms var(--ease-out-expo);
}

.cmd-fade-leave-active .cmd-dialog {
  transition:
    transform 140ms var(--ease-in-fast),
    opacity 140ms var(--ease-in-fast);
}

.cmd-fade-enter-from,
.cmd-fade-leave-to {
  opacity: 0;
}

.cmd-fade-enter-from .cmd-dialog {
  opacity: 0;
  transform: scale(0.975) translate3d(0, -10px, 0);
}

.cmd-fade-leave-to .cmd-dialog {
  opacity: 0;
  transform: scale(0.985) translate3d(0, -6px, 0);
}

@media (max-width: 540px) {
  .cmd-overlay {
    padding: 44px 12px 16px;
  }

  .cmd-esc-kbd {
    display: none;
  }

  .cmd-esc-btn {
    padding: 0 9px;
  }

  .cmd-keys {
    gap: 8px;
  }

  .cmd-meta-tag {
    max-width: 120px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .cmd-item-stagger {
    animation: none;
  }

  .cmd-header,
  .cmd-search-icon,
  .cmd-scan-beam,
  .cmd-clear-btn,
  .cmd-esc-btn,
  .cmd-try-chip,
  .cmd-item,
  .cmd-item::before,
  .cmd-item-icon,
  .cmd-item-main,
  .cmd-item-title,
  .cmd-item-desc,
  .cmd-enter-cap,
  .cmd-reset-btn,
  .cmd-fade-enter-active,
  .cmd-fade-leave-active,
  .cmd-fade-enter-active .cmd-dialog,
  .cmd-fade-leave-active .cmd-dialog {
    transition-duration: 0.01ms !important;
  }

  .cmd-scan-rail.is-scanning .cmd-scan-beam {
    animation: none;
    width: 100%;
    transform: none;
  }

  .cmd-search-icon.has-query,
  .cmd-try-chip:hover,
  .cmd-item.is-active .cmd-item-icon,
  .cmd-item.is-active .cmd-item-main,
  .cmd-enter-cap,
  .cmd-item.is-active .cmd-enter-cap,
  .cmd-item.is-active:active .cmd-enter-cap,
  .cmd-fade-enter-from .cmd-dialog,
  .cmd-fade-leave-to .cmd-dialog {
    transform: none;
  }
}
</style>
