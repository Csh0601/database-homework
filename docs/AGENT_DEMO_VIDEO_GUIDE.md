# 演示视频制作 Agent 操作手册与源码定位指南（v12.0.0）

> **本文档用途**：专供负责**自动浏览、录屏、剪辑或编排演示视频的 AI Agent** 阅读与执行。阅读本文后，Agent 可在零额外询问的情况下，直接定位本项目全部源码与素材、验证本地运行环境、以 5 种角色无误操作网站全部核心功能，并高质量录制一条兼具**生产级 UI 质感**与**数据库内核硬核实力**的完整演示视频。

---

## 一、项目速览与运行地址

| 项目属性 | 说明 |
| :--- | :--- |
| **平台全称** | 深圳大学 · 人工智能学院 × 大数据系统计算技术国家工程实验室（BDSC）· 人工智能（IEEE荣誉班）班级事务与活动管理平台 |
| **当前版本** | `v12.0.0`（生产级全栈数据库应用系统） |
| **本地运行地址** | `http://127.0.0.1:8000`（后端 FastAPI 托管最新构建的 `frontend/dist` 静态资源） |
| **健康与就绪探针** | `GET http://127.0.0.1:8000/api/health/ready`（返回 `status: "ready"`, `checks.mysql: "ok"`） |
| **OpenAPI 交互文档** | `http://127.0.0.1:8000/docs` |
| **视觉与品牌基调** | 深大荔枝红 `#7A0C35` × 科技深蓝 `#182F53` × 矿物纸底 `#F5F4F0` × 暗金 `#8A6A2F`；欢迎页采用 **20 腔深大实景黄金对数海螺画廊** |
| **数据库规模基线** | MySQL 8.0（`class_affairs_db`）：**26 张严格 BCNF 基表 / 290 列 / 23,689 行 / 51 外键 / 27 复合索引 + 5 中文 NGRAM 全文索引 / 4 生成列 / 5 视图 / 23 触发器 / 8 存储过程 / 3 存储函数 / 1 定时事件 / 3 原生 RBAC 角色 / 848 条连续 SHA-256 CDC 防篡改审计链** |
| **数据隐私状态** | 全库 171 名学生与 58 名教师姓名及邮箱已 100% 替换为**虚拟人名与虚拟邮箱**，无任何真实隐私数据，无敏感 GPA/绩点字段 |

---

## 二、源代码到底在哪里（完整源码地图）

### 2.1 仓库定位
- **本机绝对路径**：`d:\university files\year3 1st\database\bigwork`
- **公开 GitHub 仓库**：`https://github.com/Csh0601/database-homework`

> **录制合规提醒**：本机绝对路径仅用于 Agent 本地读取代码与启动脚本，**录制视频画面与字幕中切勿露出个人电脑绝对路径或系统用户名**。

### 2.2 顶层目录结构

```text
bigwork/
├── database/                  # MySQL 8.0 数据库内核 DDL/DML/高级查询/完整性校验
│   ├── 01_schema_tables.sql               # 26 张严格 BCNF 表、51 外键、27 复合 + 5 NGRAM 全文索引、4 生成列
│   ├── 02_views_triggers_procs.sql        # 5 视图、23 触发器、8 存储过程、3 存储函数、1 定时事件、3 原生 RBAC 角色
│   ├── 03_seed_realistic_data.sql         # 23,689 行仿真全量业务数据 + 848 条连续 SHA-256 CDC 链（全虚拟姓名）
│   ├── 04_advanced_queries_showcase.sql   # Q01-Q18 复杂 SQL 展示（CTE、窗口函数、ROLLUP、FULLTEXT 等）
│   ├── 05_backup_recovery_and_rbac_demo.sql # 备份恢复与 RBAC 最小权限验收脚本
│   └── verify_db_integrity.py             # 18 项数据库完整性与触发器沙盒自动验证脚本
│
├── backend/                   # FastAPI 生产级后端（Python 3.11+ + PyMySQL LIFO 连接池）
│   ├── main.py                            # 应用入口、SecurityHeadersMiddleware、_db_trace 字节注入、/api/health/ready、托管 frontend/dist
│   ├── auth.py                            # JWT 鉴权、pwd_fp 改密踢旧设备、validate_security_config、教师 uk_teacher_no const 点查
│   ├── db.py                              # 连接池、只读瞬断自动重试、写提交自动失效读缓存 Hook
│   ├── utils.py                           # 参数校验、防控制字符/NaN/CSV 注入与格式化工具
│   ├── routers/                           # 7 大业务路由模块（零 SELECT *，全参数化 SQL）
│   │   ├── dashboard_auth.py              # 登录/注册/改密/资料、多角色总览、跨三届汇总、站内待办 /api/auth/inbox
│   │   ├── activities_checkin.py          # 活动 CRUD、候补队列与自动递补、现场口令签到、投屏实时板、考勤补录纠偏
│   │   ├── finance_budget.py              # 班费专户、专项预算、报销审批/撤回、收缴确认、OLAP 月度决算、CSV 导出
│   │   ├── affairs_governance.py          # 必读通知/已读回执/未读催办、请假/逾期/双通道销假、评优投票/验真、公告与活动总结
│   │   ├── chronicle_dossier.py           # 班级数字年鉴、全班学生台账、五维成长档案与成绩单验真
│   │   ├── mentor_guidance.py             # 学业导师约谈全生命周期（学生预约/评价、导师确认/邀约/归档、辅导员匿名覆盖督导）
│   │   └── kernel_lab.py                  # 数据库内核实验室（26 表拓扑、11 预设 EXPLAIN、7 组 A/B 加速对比、CDC 验真、5 路 NGRAM 全文检索）
│   └── services/
│       ├── cache_invalidator.py           # 班级级短 TTL 读缓存与写提交自动失效引擎
│       ├── chronicle_service.py           # 班级年鉴与出勤率安全降级聚合服务
│       ├── finance_summary.py             # 财务汇总与对账计算服务
│       ├── kernel_audit.py                # 元数据拓扑、EXPLAIN JSON 解析、SHA-256 CDC O(1) 尾指纹验真
│       └── rate_limit.py                  # 登录与敏感接口多桶速率限制器
│
├── frontend/                  # Vue 3 + Vite 6 + ECharts 5 现代前端（Impeccable 0 警告）
│   ├── public/branding/                   # 官方原色透明 Logo 与 20 张深大实景高清图
│   │   ├── szu-logo-white.svg             # 深圳大学白色反白校徽校名（严禁改色）
│   │   ├── szu-emblem.svg                 # 深圳大学校徽（严禁改色）
│   │   ├── szu-ai-logo-cutout.png         # 人工智能学院透明原色蓝院徽（严禁加 filter 改色）
│   │   ├── szu-bdsc-logo-cutout.png       # 大数据国家工程实验室透明原色蓝绿徽标（严禁加 filter 改色）
│   │   └── campus/szu-01.jpg ~ szu-20.jpg # 20 张深大校园与 AI 学院实景高清图（填满海螺 20 腔）
│   └── src/
│       ├── App.vue                        # 全局壳层、路由模块调度、快捷键、全局错误边界与拦截弹窗
│       ├── styles/tokens.css              # 全站色彩、阴影、层级、字体设计令牌
│       ├── styles/design-system.css       # 矿物纸肌理、卡片、表格、按钮、徽章统一设计系统
│       ├── api/client.js                  # HTTP 客户端（20s 超时、GET 瞬断重试、429 解析、_db_trace 采集）
│       ├── views/                         # 9 大核心页面视图（见下表）
│       └── components/                    # 70+ 高内聚业务与通用 UI 组件（见下表）
│
├── models/                    # PowerDesigner CDM / LDM / PDM 建模脚本与校验工具
├── scripts/                   # 一键初始化、压测、安全验收、RBAC 验收、UI 几何审计脚本
└── docs/                      # 课程设计报告、分镜脚本、数据溯源、UI 规范与性能评测报告
    ├── 5分钟系统展示视频_分镜脚本与逐字演讲稿.md   # 可直接参考的中文演讲词与节奏蓝本
    ├── 数据库课程设计报告_IEEE班级事务与活动管理平台.md
    ├── DB_QUERY_PERFORMANCE_REPORT.md
    ├── DATA_SOURCES_AND_PROVENANCE.md
    └── UI_DESIGN_SPEC.md
```

### 2.3 页面与源码组件精确映射表（便于视频 Agent 查阅界面元素或做代码讲解镜头）

| 页面 / 浮层名称 | 主视图文件（`frontend/src/`） | 核心子组件（`frontend/src/components/`） |
| :--- | :--- | :--- |
| **访客欢迎页 & 登录页** | `views/WelcomePortalView.vue` | `welcome/ConchSpiralGallery.vue`、`welcome/ConchPhotoLightbox.vue`、`welcome/WelcomeAuthPanel.vue` |
| **顶部导航与个人菜单** | `App.vue` | `layout/AppMasthead.vue`、`ProfileAndPasswordModals.vue`、`NotificationCenterDrawer.vue`、`CommandPalette.vue` |
| **角色专属总览工作台** | `views/DashboardView.vue` | `dashboard/StudentWorkbench.vue`、`dashboard/CommitteeWorkbench.vue`、`dashboard/CommitteeReminderDrawer.vue`、`dashboard/TeacherWorkbench.vue`、`dashboard/ClassScheduleCalendarPanel.vue`、`dashboard/StudentAffairsRecordPanel.vue` |
| **班级活动与现场签到** | `views/ActivitiesView.vue` | `activities/ActivitySpotlightBanner.vue`、`activities/ActivityDetailDrawer.vue`、`activities/ActivityAttendanceTab.vue`、`activities/CheckinProjectorModal.vue`、`activities/ActivityPassModal.vue`、`activities/ActivitySummaryTable.vue`、`activities/ActivityTelemetrySection.vue` |
| **班费申请 / 班费管理** | `views/FinanceView.vue` | `finance/StudentFeeApplyWorkspace.vue`（学生专属）、`finance/TreasuryEquilibriumBar.vue`、`finance/BudgetMatrixPanel.vue`、`finance/ClaimAuditPanel.vue`、`finance/LedgerStreamPanel.vue`、`finance/FeeRosterPanel.vue`、`finance/FinanceOlapRollupPanel.vue`、`finance/FinancePrintStatement.vue`、`finance/LedgerAuditVerifyModal.vue` |
| **班级通知与回执督办** | `views/NoticesView.vue` | `notices/NoticeSplitReader.vue`、`notices/NoticeUnreadDrawer.vue`、`notices/NoticeConfirmCharts.vue`、`notices/NoticeModals.vue` |
| **请假申请与逾期销假** | `views/LeaveView.vue` | `leave/LeaveAnalyticsBanner.vue`、`leave/LeaveFormModals.vue` |
| **评优投票与民主审查** | `views/VotingView.vue` | `voting/BallotRaceTrack.vue`、`voting/CandidateGalleryCard.vue`、`voting/CandidateCompareDrawer.vue`、`voting/PollIntegrityVerifyPanel.vue`、`voting/VotingModals.vue` |
| **公告与活动复盘总结** | `views/AnnouncementsView.vue` | `announcements/ActivitySummarySection.vue`、`announcements/AnnouncementFormModals.vue` |
| **班级年鉴与个人档案** | `views/ClassChronicleView.vue` | `chronicle/IsometricActivitySkyline.vue`、`chronicle/ChronicleTimelineFeed.vue`、`chronicle/StudentDossierDrawer.vue`、`chronicle/TranscriptPrintSheet.vue`、`chronicle/TranscriptVerifyModal.vue`、`chronicle/FacultyDirectoryDrawer.vue` |
| **学业导师约谈抽屉** | 全局挂载抽屉 | `mentoring/MentorGuidanceDrawer.vue`、`mentoring/MentorStudentTab.vue`、`mentoring/MentorAdvisorTab.vue`、`mentoring/MentorCoverageTab.vue` |
| **触发器拦截弹窗 / 提示** | 全局挂载 | `TriggerInterceptModal.vue`、`ui/AppToastStack.vue`、`ui/AppErrorBoundary.vue` |

---

## 三、启动服务、健康检查与录制前数据复位（必读 SOP）

### 3.1 检查本地服务是否已就绪
在项目根目录执行：
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health/ready"
```
看到 `"status": "ready"`、`"version": "12.0.0"`、`"mysql": "ok"` 以及 `class_info: 3, student: 171, teacher: 58` 即代表环境完全可用，可直接打开 `http://127.0.0.1:8000` 开始录制。

### 3.2 若服务未启动，手动启动命令
1. **启动 MySQL 8.0**（若端口 `3306` 未监听）：
   - 可运行项目一键脚本 `.\start_windows.ps1`（macOS/Linux 运行 `./start_unix.sh`），或确认本地 MySQL 8.0 服务已运行。
2. **启动 FastAPI 后端**（在项目根目录）：
   ```powershell
   python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```
3. **仅当修改了前端代码时才需重新构建**：
   ```powershell
   npm --prefix frontend run build
   ```

### 3.3 录制前 / 多遍重录的洁净数据复位（强烈推荐！）
若录制过程中演示了真实的写操作（如签到、提交报销、审批请假、投票、确认通知、预约导师等），**在正式重录前务必执行复位命令**，确保数字基线 100% 一致：
```powershell
python scripts/init_database.py --force
python database/verify_db_integrity.py --skip-import
```
复位成功后的标准基线：
- **总行数**：精确 `23,689` 行（26 张表）
- **CDC 审计链**：精确 `848` 条（SHA-256 校验 100% 通过）
- **三届班费结余**：2024 级 `¥7,800.00` / 2025 级 `¥4,590.00` / 2026 级 `¥1,760.00`
- **示范学生许明川（`2024150065`）**：待缴班费 `1` 批（`¥100.00`）、待确认必读通知 `3` 条、绑定学业导师 `程砚秋`

---

## 四、四类角色演示账号与权限隔离矩阵

> **所有演示账号密码统一为：`123456`**（全库均为虚拟人名，安全合规）。

| 角色身份 | 登录入口选项卡 | 账号（学号/工号） | 姓名 | 密码 | 核心演示亮点 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **普通学生（2024 级）** | `学生登录` | `2024150065` | **许明川** | `123456` | 个人工作台、班费申请（零管理泄露）、41 条通知分栏签收、满员活动候补队列、导师约谈与 5 星评价、个人五维成长档案 |
| **班长 / 班委（2024 级）** | `班委登录` | `2024401016` | **顾景行** | `123456` | 班委工作台与一键催办抽屉、**现场签到投屏大屏**、全班班费收支/预算/报销/OLAP 决算、通知已读率图表与未读名单催办 |
| **班长 / 班委（2025 级，备选）** | `班委登录` | `2025681126` | **林书瑶** | `123456` | 展示 2025 级独立班级隔离数据与动态打印抬头 |
| **专职辅导员（跨三届统筹）** | `教师登录` | `T2024001` | **陆承安** | `123456` | **顶栏 `2024级/2025级/2026级` 毫秒级跨届切换**、跨三届督导总览、四大审批工作台、逾期未销假预警、**导师约谈匿名覆盖督导（严格零纪要泄露）** |
| **学术导师（跨三届带教）** | `教师登录` | `T2024007` | **程砚秋** | `123456` | 跨 2024–2026 级 5 名指导学生名册、跨届约谈确认/主动邀约/纪要归档、一键批假与调阅学生档案 |

### 角色导航栏精确名称对照（用于自动化定位菜单按钮）

| 模块 Key | 学生端（`STUDENT`） | 班委端（`COMMITTEE`） | 教师端（`TEACHER`） |
| :--- | :--- | :--- | :--- |
| `dashboard` | `个人工作台` | `班委工作台` | `督导总览` |
| `activities` | `班级活动` | `活动组织` | `活动考勤` |
| `finance` | `班费申请` | `班费管理` | `经费审批` |
| `notices` | `班级通知` | `通知督办` | `通知督导` |
| `leaves` | `请假申请` | `请假申请` | `请假审批` |
| `voting` | `评优投票` | `评优投票` | `评优审查` |
| `announcements` | `公告与总结` | `公告与总结` | `公告与总结` |
| `chronicle` | `个人档案` | `班级年鉴` | `班级档案` |

---

## 五、网站全流程操作教学（含精确 DOM 选择器与必拍镜头）

> **重要防坑提醒**：登录接口配有防爆破限流（同一账号短时间连续输错密码会触发 `HTTP 429` 锁定倒计时）。自动化脚本务必确保账号与密码 `123456` 拼写正确。

### 通用操作（登录 / 导航 / 退出 / 快捷键）

1. **打开欢迎页**：访问 `http://127.0.0.1:8000`
2. **进入统一身份登录**：点击主按钮 `button.hero-primary-cta`（文本：`进入统一身份登录`）
3. **选择身份选项卡**：点击 `button.role-seg-tab`（按文本 `学生登录` / `班委登录` / `教师登录` 定位）
4. **输入账号与密码**：
   - 账号框：`#portal-account-input`
   - 密码框：`#portal-password-input`
   - 提交按钮：`button[type="submit"]`（或直接按 `Enter`）
   - 登录成功后屏幕**右下角**会浮现 `登录成功` Toast（绝不遮挡顶部操作区）
5. **切换主导航模块**：点击 `nav.masthead-nav button.masthead-nav-btn:has-text("<模块名>")`
6. **打开站内待办中心抽屉**：点击顶栏铃铛 `button.masthead-inbox-btn`
7. **打开全局命令面板（跨模块检索）**：按键盘 `Ctrl+K`（macOS `Cmd+K`）或点击 `button.masthead-cmd-btn`
8. **页内快速聚焦搜索框**：在任意带搜索框的业务页面按键盘 `/`
9. **关闭任意弹窗 / 抽屉 / 灯箱**：按键盘 `Esc`
10. **退出当前账号切换下一个角色**：
    - 点击顶栏右上角用户菜单 `button.user-menu-trigger`
    - 点击下拉菜单底部 `退出登录`（或清除 `localStorage` 后刷新回欢迎页，但**录屏时建议直接演示点击菜单退出，过渡最自然**）

---

### 阶段 1：访客欢迎页与 20 腔深大黄金海螺（建议时长 35–45 秒）

- **画面重点**：
  1. 展示深大荔枝红渐变典藏舞台、左侧三枚官方原色联合标识（深圳大学校徽校名、人工智能学院蓝徽、大数据国家工程实验室蓝绿徽）与利落两行标题「人工智能（IEEE荣誉班） / 班级事务与活动管理平台」。
  2. 悬停/依次点击右侧 **20 腔黄金对数海螺**（`.conch-chamber-piece`）的不同深大校园实景切片，展示底部 Dock 预览条实时联动切换。
  3. 点击底部 Dock 的**重播螺旋按钮**（`.dock-replay-btn`，图标 `RotateCcw`）或海螺中心珍珠金核，拍摄 **876ms 20 腔对数螺旋展开动画**（极具高级感！）。
  4. 点击 `全览放大` 打开 20 图全屏高清灯箱（`ConchPhotoLightbox`），用键盘 `ArrowRight` 顺畅切换 2–3 张高清实景图，展示底部 20 张缩略胶片条居中联动，按 `Esc` 关闭灯箱。
  5. 点击 `button.hero-primary-cta`（`进入统一身份登录`）切入三段式滑块登录卡片，演示切换 `学生登录` / `班委登录` / `教师登录` 的平滑滑块动画。

---

### 阶段 2：普通学生视角（`2024150065` 许明川 · 建议时长 75–90 秒）

- **核心解说点**：「真正的生产级角色隔离——学生只看与自己有关的待办与申请，绝不混入班费流水审批或全班已读率排行。」
- **操作路径与必拍动作**：
  1. **个人工作台**（`个人工作台`）：
     - 展示顶栏个人身份卡、左右等高双栏（「学业导师与班务联络」与「个人第二课堂出勤与积分」环形仪表盘）、深圳大学学期校历与日常排期。
     - 点击 `button.sw-mentor-cta-btn`（`导师约谈 / 纪要`）打开 **学业导师约谈抽屉**，展示绑定导师 `程砚秋`、既有指导记录与 5 星评价交互，切到「预约新约谈」展示 5 项议题矩阵，按 `Esc` 关闭。
  2. **班级活动**（`班级活动`）：
     - 展示顶部深海军蓝焦点横幅（`ActivitySpotlightBanner`）与下方活动列表；
     - 滚动展示满员活动的 **「加入候补（当前排队人数）」** 机制（MySQL FIFO 候补表 + 存储过程 `sp_promote_waitlist_safe` 自动递补）；
     - 点击任意活动打开 `ActivityDetailDrawer`，展示活动详情、学生个人考勤与电子入场券，按 `Esc` 关闭。
  3. **班费申请**（`班费申请` — **权限隔离重点镜头**）：
     - 强调学生端彻底隐藏了管理端账本/审批/OLAP 决算，仅提供专属「个人应缴班费」与「发起班费使用 / 报销申请」双卡工作区；
     - 点击精准按钮 `button.hero-cta:has-text("新建班费申请")`（**注意：千万不要点左侧「立即缴纳本人班费」，除非你想演示真实缴费并在录完后复位库！**），在金额框 `#stu-apply-amount` 输入 `128.5`，展示实时格式化金额预览 `¥128.50`，随后关闭弹窗。
  4. **班级通知**（`班级通知`）：
     - 展示双栏阅读器（`NoticeSplitReader`）：左侧 41 条通知目录清晰舒展、红/金/蓝顶部状态色带分明；点击 2–3 条切换阅读右侧 Markdown 正文与底部签收回执栏（可选演示点击 `确认收到通知` 拍摄「翠玉落章」签收动效）。
  5. **评优投票**（`评优投票`）：
     - 展示顶部横向评优 Tab 栏与深蓝高对比进度横幅（`已投 1 / 3 票`），勾选 2 名候选人打开 `CandidateCompareDrawer`（并排对比抽屉），按 `Esc` 关闭。
  6. **个人档案**（`个人档案`）：
     - 展示个人第二课堂成长总览、点击打开 `StudentDossierDrawer`（五维成长雷达图毛玻璃 Tooltip）与可打印/防伪验真成绩单。

---

### 阶段 3：班委视角（`2024401016` 顾景行 · 建议时长 75–90 秒）

- **核心解说点**：「高频班务运营效率工具——一键催办、大屏签到投屏、班费透明台账与多维 OLAP 决算。」
- **操作路径与必拍动作**：
  1. **班委工作台**（`班委工作台`）：
     - 展示顶部 2×2 KPI 卡与中部完全底缘齐平的「近期活动与签到进度」+「专项预算执行概览」（可点击 `展开全部 15 项预算` 演示平滑展开再收起）；
     - 点击顶部 `一键催办清单` 打开 `CommitteeReminderDrawer`，展示按宿舍楼栋分组的未缴班费话术与未读通知一键复制功能，按 `Esc` 关闭。
  2. **活动组织 · 现场签到投屏大屏**（`活动组织` — **全场最炫交互镜头之一**）：
     - 点击带有「现场签到中」标签的活动卡片或按钮打开 **投屏大屏（`CheckinProjectorModal`）**；
     - 展示 6 位等宽数字签到口令砖、GPU 进度条、倒计时与右侧实时签到播报流，按 `Esc` 关闭；
     - 打开活动详情抽屉，切换「报名名册」（展示 1×4 紧凑 KPI 格）与「考勤签到」Tab（展示班委手动补录/纠偏功能），按 `Esc` 关闭。
  3. **班费管理**（`班费管理`）：
     - 展示顶部的深海军蓝玻璃态资金平衡条（`TreasuryEquilibriumBar`：`总收入 ¥24,500 / 支出 ¥16,700 / 结余 ¥7,800`）；
     - 依次切换 5 个核心子页签：
       - `专项预算执行`（横向对比 ECharts 图 + 预算执行矩阵）
       - `报销经办台账`（点击表头 `申请金额 ↕` / `经办 / 时间 ↕` 演示即时列排序）
       - `班费收缴名册`（左侧 5 期批次切换 + 右侧实缴名单筛选）
       - `资金收支流水`（筛选 + CSV 导出入口）
       - `月度决算汇总`（**数据库 `WITH ROLLUP` OLAP 决算面板**，点击某个月份行演示下钻筛选流水）
     - 点击页头 `账实核验` 按钮打开 `LedgerAuditVerifyModal` 展示账实守恒实时核验。
  4. **通知督办**（`通知督办`）：
     - 展示管理端专属的**必读确认率分析图表**，点击某条通知的 `查看未读名单` 打开 `NoticeUnreadDrawer` 展示未签同学与一键催办话术。
  5. **公告与总结**（`公告与总结`）：
     - 展示班级公示与已结项活动的图文复盘总结。

---

### 阶段 4：辅导员视角（`T2024001` 陆承安 · 建议时长 60–75 秒）

- **核心解说点**：「跨 2024 / 2025 / 2026 三届 171 名学生统一督导，审批把关与师生隐私边界并重。」
- **操作路径与必拍动作**：
  1. **督导总览 + 跨三届切换**（`督导总览` — **核心亮点镜头**）：
     - 展示紧凑精致的辅导员 Hero 卡片（带 `待审 21 项`、`逾期未销假 (3) ->` 醒目预警）与三张跨届概览卡（2024 级 60 人 / 2025 级 62 人 / 2026 级 49 人）；
     - 点击顶栏 `.masthead-grade-switcher` 中的 **`2025级`** 再切回 **`2024级`**，拍摄丝滑的白色滑动胶囊动画与全页数据、余额、待办数字毫秒级联动刷新！
  2. **导师约谈覆盖督导抽屉**（**隐私治理亮点镜头**）：
     - 点击 Hero 右侧 `导师约谈覆盖督导` 按钮，打开 `MentorCoverageTab`；
     - 画面短暂停留在顶部隐私声明横幅：**「严格保护师生科研与学业指导纪要隐私，不展示任何谈话正文」**，同时展示全班 60/60 导师配对率、51.7% 约谈覆盖率与待跟进学生吸顶滚动表，按 `Esc` 关闭。
  3. **请假审批**（`请假审批`）：
     - 展示请假类型环形图 + 月度堆叠趋势 EChart，点击红标芯片筛选「逾期未销假」，展示审批总表排序功能。
  4. **全局命令面板 & 站内待办中心**：
     - 按 `Ctrl+K` 打开 `CommandPalette`，输入关键词 `科研` 或 `许明川`，展示 **5 路 MySQL 中文 NGRAM 全文检索** 毫秒级聚合命中，回车直达对应记录；
     - 点击顶栏铃铛 `button.masthead-inbox-btn` 打开全站统一待办中心抽屉。

---

### 阶段 5：学术导师视角（`T2024007` 程砚秋 · 建议时长 25–35 秒）

- **操作路径与必拍动作**：
  1. 切换登录学术导师账号 `T2024007` / `123456`。
  2. 在 `督导总览` 展示**跨 2024–2026 级 5 位本人指导学生名册**（可按年级筛选），直观呈现“导师只聚焦自己名下跨届学生，而辅导员统筹三届全班”的真实高校业务建模。
  3. 点击某位学生的 `约谈/纪要` 打开导师专属 `MentorAdvisorTab`，展示待确认约谈处理、主动发起邀约与指导纪要归档功能。

---

### 阶段 6：数据库内核与企业级工程硬核展示（课程设计加分项 · 建议时长 45–60 秒）

视频 Agent 可通过以下两种方式之一（或结合画中画 / 分屏）展示底层数据库实力：

1. **方式 A：直接打开 Swagger UI（`http://127.0.0.1:8000/docs`）或用轻量脚本/终端可视化展示真实接口返回**
   - `GET /api/kernel/schema-topology`：展示 **26 张 BCNF 表 / 23,689 行 / 27 复合索引 + 5 中文 NGRAM 全文索引 / 4 生成列 / 23 触发器 / 8 存储过程**。
   - `POST /api/kernel/explain-ab`（传 `{"preset_id": "checkin_record_covering_rollup"}`）：现场对比全表扫描 4,168 行 vs 覆盖索引 `idx_chkrec_sess_status_stu` 仅扫 42 行（**-99.0% 扫描量，实测加速 `38.49x`**）。
   - `GET /api/kernel/cdc-audit`：展示 **848 条防篡改 SHA-256 哈希链 100% 闭合验真**（覆盖 5 张核心业务表）。
   - `GET /api/health/ready`：展示工业级 K8s 就绪探针、连接池指标与读缓存命中率（高频接口热态 p50 低至 **3.8–7.3ms**）。
2. **方式 B：演示数据库触发器实战拦截（前端可视化弹窗！）**
   - 在任何非法业务边界（如报销超预算或重复打卡/越界操作），MySQL 触发器抛出 `SQLSTATE '45000'`，前端自动弹出 **`TriggerInterceptModal.vue`**，以数据库底层拦截卡片直观呈现触发器名、SQL 规则与零脏数据回滚保护！
3. **方式 C：彩蛋镜头 — 响应式适配**
   - 将浏览器视口瞬间切换至 `390×844`（手机竖屏）快速滑过欢迎页 20 腔海螺与工作台，证明桌面/平板/移动端全视口 `0px` 横向溢出。

---

## 六、录屏参数、节奏与绝对红线（视频 Agent 必守）

### 6.1 推荐录屏技术规格
- **分辨率**：`1440×900` 或 `1920×1080`（推荐 `1440×900` @ `device_scale_factor=2` 输出清晰 `2880×1800` 再缩放到 `1080p`，字体与图表锐度最佳）。
- **帧率**：`30fps` 或 `60fps`（海螺展开动画 876ms 与滑块过渡在 60fps 下最丝滑）。
- **节奏控制**：
  - 每次路由跳转或抽屉打开后等待 `600–900ms` 让入场过渡与 ECharts 图表渲染完毕再停留展示 `2–3s`；
  - 每次滚动使用平滑滚动（`behavior: 'smooth'` 或分步滚轮），避免瞬间跳变；
  - 鼠标移动模拟自然贝塞尔轨迹并在点击前短暂停顿 `200ms`，提升演示观赏性。

### 6.2 推荐 6 分钟完整分镜结构

| 章节 | 时长 | 角色 | 核心画面 |
| :--- | :--- | :--- | :--- |
| **01 开场与品牌门户** | `0:00 – 0:45` | 访客 | 欢迎页三联原色 Logo → 20 腔海螺重播展开 → 高清灯箱切图 → 三段滑块登录页 |
| **02 学生端隔离体验** | `0:45 – 2:10` | 学生（许明川） | 个人工作台 → 导师约谈抽屉 → 活动候补 → 专属班费申请（无管理泄露）→ 41 条通知分栏签收 → 评优对比 → 五维档案雷达 |
| **03 班委高效治理** | `2:10 – 3:35` | 班委（顾景行） | 对称工作台 + 一键催办 → **现场签到投屏大屏** → 班费 5 Tab（排序/预算图/OLAP ROLLUP/账实核验）→ 通知未读追踪 |
| **04 辅导员跨三届与导师** | `3:35 – 5:00` | 辅导员（陆承安）+ 导师（程砚秋） | **跨 2024/2025/2026 级顶栏切换** → 导师约谈匿名覆盖督导（零正文泄露）→ 请假逾期筛选 → `Ctrl+K` 全文检索 → 学术导师跨三届 5 生名册 |
| **05 数据库内核与结尾** | `5:00 – 6:00` | 内核 / 响应式 | 26 表拓扑 + `38.49x` 覆盖索引 A/B 对比 + 848 条 SHA-256 CDC 验真 + 390px 移动端一瞥 + 回到欢迎页定格收尾 |

> 如需逐句中文配音旁白参考，可直接读取同目录下：[5分钟系统展示视频_分镜脚本与逐字演讲稿.md](./5分钟系统展示视频_分镜脚本与逐字演讲稿.md)。

### 6.3 绝对红线（严禁违反）
1. **严禁修改三枚官方 Logo 颜色**：不得对 `szu-logo-white.svg`、`szu-ai-logo-cutout.png`、`szu-bdsc-logo-cutout.png` 施加任何滤镜或换色处理。
2. **严禁出现真实师生姓名、真实邮箱或敏感 GPA/绩点词汇**：全部人名必须使用系统中已脱敏的虚拟人名（许明川、顾景行、陆承安、程砚秋等）。
3. **严禁露出本机个人路径**：录屏、剪辑字幕或终端演示时切勿暴露本机盘符目录名或个人用户名。
4. **写操作须闭环清理**：如果录制了真实的提交/审批/缴费动作，录制结束后执行 `python scripts/init_database.py --force` 将数据库恢复至洁净的 `23,689` 行基线。
