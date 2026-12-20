# 深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台 — 20 轮 × 4 子代理全栈优化工程台账（`v7.0.0 -> v8.0.0`）

> **项目主体**：深圳大学 · 人工智能学院 × 大数据系统计算技术国家工程实验室（BDSC）  
> **覆盖建制**：2024 级（`IEEE202401`，60 人）、2025 级（`IEEE202501`，62 人）、2026 级（`IEEE202601`，49 人）共 171 名在籍本科生、1 位专职辅导员及 57 位学业导师  
> **迭代规模**：20 轮次 × 4 并行子代理（共计 80 个专项子代理），版本由 `v7.0.0` 演进至 `v8.0.0 Production Release`  
> **核心基线**：MySQL 8.0.40（24 表 · 4,014 行） · FastAPI + PyMySQL · Vue 3.5 + Vite 6 · SAP PowerDesigner 16.7

---

## 一、六大核心优化目标完成总览

### 重点 1：三角色严格分权与专属界面隔离

系统在登录入口（`WelcomePortalView.vue`）、82px 顶部导航栏（`App.vue`）、页面级路由/组件挂载以及后端 RBAC 守卫（`backend/auth.py`）四层同步落地 **普通学生（`STUDENT`）**、**班委（`COMMITTEE`）**、**教师（`TEACHER`，含专职辅导员 `陆承安` 与 57 位学业导师）** 的职责分离（SoD）与数据隐私边界：

| 业务域（8 大导航模块） | `STUDENT`（普通学生，如 `2024150065` 许明川） | `COMMITTEE`（班委，如 `2024401016` 顾景行 / `2025681126` 林书瑶） | `TEACHER`（辅导员 `T2024001` 陆承安 / 57 位学业导师） |
| :--- | :--- | :--- | :--- |
| **1. 工作台 (`dashboard`)** | **个人工作台**（`StudentWorkbench.vue`）：个人待办、积分、导师配对与深大校历，隐藏全班事务总表 | **班委工作台**（`CommitteeWorkbench.vue`）：本班活跃指标、校历与 8 列事务总表（掩码 `leave_count` / `poll_votes_cast`） | **督导总览**（`TeacherWorkbench.vue`）：顶栏支持 `2024级 / 2025级 / 2026级` 一键跨届切换 |
| **2. 活动 (`activities`)** | **班级活动**：浏览、防超卖抢报/退报、6 位口令签到、电子入场券与 `.ics` 导出；隐藏预算元数据 | **活动组织**：活动完整增删改查（`ActivityFormModals.vue`）、发布签到场次、考勤积分一键结算 | **活动考勤**：跨三届只读督导报名与考勤明细，隐藏抢报与编改控件 |
| **3. 班费 (`finance`)** | **班费申请**（`StudentFeeApplyWorkspace.vue`，`view_scope=STUDENT_APPLY`）：仅见本人待缴批次与本人报销申请，零暴露全班余额、预算与流水 | **班费管理**：预算编制、发起收缴与缴费确认、报销经办、全班资金流水、A4 打印对账单与防注入 CSV 导出（无终审权） | **经费审批**：独占预算审批与报销核销终审（超支触发 `SQLSTATE '45000'` 拦截）、`WITH ROLLUP` 多维决算 |
| **4. 通知 (`notices`)** | **班级通知**：分级阅览与必读签收确认，API 隐藏全班签收率与未读统计 | **通知督办**：发布/修改/删除通知、未读名单反半连接穿透与按沧海公寓楼栋复制催办文案（`reminderCopy.js`） | **通知督导**：发布/管理督办通知，查阅全班签收率（`fn_notice_confirm_rate`）与未读名单 |
| **5. 请假 (`leaves`)** | **请假申请**：提交病假/事假/竞赛公假及返校销假，仅限本人记录 | **请假申请**：提交本人请假与返校销假，严禁越权审批他人 | **请假审批**：全班及跨届审批台，支持「仅看我指导的学生」过滤并批准/驳回 |
| **6. 评优 (`voting`)** | **评优投票**：参选申报、无记名限额投票与 `IEEE-VOTE-XXXXXXXX` 回执码，隐藏实时票数与排名 | **评优投票**：发起/结束投票项目与规则管理，同样隐藏投票期实时排名（`BallotRaceTrack.vue` 仅作参投率监管） | **评优审查**：独占候选人资格审查（`QUALIFIED` / `PENDING` / `REJECTED`）与法定参投率（`>= 66.7%`）监督 |
| **7. 公告 (`announcements`)** | **公告与总结**：只读浏览班规、喜报与活动复盘总结 | **公告与总结**：发布/修改/删除班级公告与 1:1 活动复盘总结归档 | **公告与总结**：跨届只读督导公告与活动复盘归档，界面隐藏编辑控件避免误触 403 |
| **8. 档案 (`chronicle`)** | **个人档案**：锁死本人 5 维成长档案（`allowSwitchStudent=false`）、9:14 个人海报与防伪二维码实践成绩单，隐藏班费流水与同学档案 | **班级年鉴**：本班四源 `UNION ALL` 时间轴、2.5D 活跃天际线与本班同学档案切换查阅（跨届返回 HTTP 403） | **班级档案**：跨 2024/2025/2026 三届年鉴概览与全员档案穿透查阅（`allowSwitchStudent=true`） |

- **自动化渗透与业务流验证**：运行 `scripts/verify_rbac_boundaries.py` 实测 **`26/26` 项** 未登录 401 守卫、真实登录、学生隐私隔离、班委跨届/隐私边界及教师跨三届零敏感学业字段审计全部通过；运行 `scripts/verify_api_workflows.py` 实测 **`24/24` 项** 学籍注册校验、活动/通知/公告 CRUD 往返、触发器拦截、83 条 CDC 审计链与三届账本余额核验全部通过且零测试残留。

---

### 重点 2：全量真实数据与爬取内容溯源建档

完整构建三层数据溯源体系并沉淀为 [DATA_SOURCES_AND_PROVENANCE.md](./DATA_SOURCES_AND_PROVENANCE.md)：

1. **三届真实学籍与导师映射（171 名学生 + 58 位教职工）**：
   - `class_info` 与 `student` 100% 对齐学院备案《IEEE班学生导师信息表》：**2024 级 60 人**（含二次选拔/跨院转入真实学号）、**2025 级 62 人**、**2026 级 49 人**，共计 **171 名真实学号与姓名**；完整保留 6 条真实教务异动备注（4 条 `已换导师`、1 条 `导师离职`、1 条 `待分配导师` `mentor_teacher_id = NULL`）。
   - `teacher` 表收录 **1 位专职辅导员（陆承安，沧海校区致真楼 1002）** 与 **57 位真实学业导师**（含执行班主任方致远及三届班主任宋景明、韩修远、苏婉清）。
2. **官方页面考据与三校区空间边界**：
   - 结构化采编自大数据系统计算技术国家工程实验室官网（`https://bdsc.szu.edu.cn/index.htm`、`rcdw/gdry.htm`、`info/1212/{1919..1995}.htm`）、深圳大学人工智能学院官网（`https://ai.szu.edu.cn/`、`info/1073~1075/*`、`bkspy/zyjs/rgznieeeryb.htm`）与深圳大学 2026–2027 秋季校历（`https://www.szu.edu.cn/xxgk/xl.htm`）。
   - 严格校准三校区物理空间边界：**沧海校区**（致真楼 1002/1007/1008/1015/图灵会议室、致腾楼 223 机房、致理楼及沧海社区 `秋瑟/冬筑/春笛/夏筝` 宿舍组团）、**粤海校区**（汇星楼、汇研楼 810/820、汇智楼研讨室、汇典楼、元平体育馆羽毛球场、文山湖、校医院）、**丽湖校区**（启明楼、守正楼、声学/步态联合实验室及毗邻的深圳大学总医院），杜绝跨校区地名错配。
3. **校园实景照片与三方原色官方徽标**：
   - `frontend/public/branding/campus/` 收录 **12 张深大实景高清摄影图**（`szu-01.jpg`–`szu-12.jpg`，元数据定义于 `frontend/src/utils/szuCampusPhotos.js`），在 `ConchSpiralGallery.vue` 海螺对数螺旋切片画廊与全屏灯箱中展示。
   - `SzuJointBrand.vue` 与 `brandMeta.js` 集成 **深圳大学（`szu-logo-white.svg` 等）× 人工智能学院（`szu-ai-logo.png`）× 大数据系统计算技术国家工程实验室（`szu-bdsc-logo-cutout.png`）** 三方原色透明轮廓徽标，在 82px 深酒红报头上清晰呈现、无白框底衬。

---

### 重点 3：低饱和深大×AI高质感视觉、丝滑微动效与去 AI 味文案

1. **80 / 15 / 5 退饱和色阶系统（`frontend/src/styles/tokens.css` & `design-system.css`）**：
   - **80% 矿物纸白与中性石板灰**：主画布 `#F6F7F8`、次级衬底 `#EFF1F4`、卡片高台 `#FFFFFF`、石板墨色正文 `#141C26`。
   - **15% 校院双主色**：低饱和深大酒红 `#7A0C35`（报头与主按钮）搭配牛津石板海军蓝 `#182F53`（科研/校历与辅助强调）。
   - **5% 语义强调色**：沉稳古铜金 `#8A6A2F`（待审/荣誉标尺）与学术鼠尾草绿 `#1F6A58`（合规/到账/已签收）。
   - 彻底清除全站高饱和霓虹渐变与硬偏移卡通阴影，统一采用 `0px` 建筑直角与冷石板低透明多层阴影。
2. **显式属性微动效与无障碍降级**：
   - 统一采用 `--ease-out-quart: cubic-bezier(0.22, 1, 0.36, 1)` 与 `--ease-out-expo: cubic-bezier(0.16, 1, 0.3, 1)`，全站组件显式声明过渡属性（零 `transition: all`），并完整接入 `@media (prefers-reduced-motion: reduce)` 与 JS `prefersReducedMotion()` 静态降级。
3. **内外分层信息密度与去 AI 味文案**：
   - 外层列表卡片保留核心识别信息与状态徽章，复杂明细、单据凭证与成员档案下沉至内层侧滑抽屉（如 `ActivityDetailDrawer.vue` `660px`、`StudentDossierDrawer.vue` `680px`、`BaseDrawer.vue` 默认 `560px`）。
   - 全面清理全站晦涩工程黑话与 AI 套话，统一为贴合高校师生日常沟通的自然中文文案（详载于 [UI_DESIGN_SPEC.md](./UI_DESIGN_SPEC.md)）。

---

### 重点 4：课程设计（`Lab 04` + `选题 07`）100% 覆盖与非学院官网定位隔离

1. **核心功能全量补齐**：
   - **新生学籍自助激活注册**：`POST /api/auth/register`（`backend/routers/dashboard_auth.py`）与门户注册表单校验深圳大学 10 位本科生学号及已激活防重（非法学号返回 400 中文提示，已存在学号返回 409 中文提示）。
   - **活动、通知与公告完整生命周期 CRUD**：`activities_checkin.py` 补齐 `POST / PUT / DELETE /api/activities/{id}`，并与内核触发器 `trg_before_activity_delete` 联动保护已结算历史活动；`affairs_governance.py` 补齐通知与公告完整 `PUT / DELETE`。
   - **双通道过期活动自动关闭**：数据库定时事件 `evt_auto_close_expired_activities`（每 5 分钟调度 `sp_auto_close_expired_activities`）与后端入口惰性检查 `_auto_close_expired_activities_safely()` 协同运行，借助复合索引 `idx_activity_status_endtime` 高效巡检关闭过期活动。
   - **MySQL 存储函数与 1:1 总结中心**：新增 `fn_budget_remaining_quota(budget_id)` 与 `fn_notice_confirm_rate(notice_id)` 并在财务/活动/通知路由直接调用；`AnnouncementsView.vue` 将「班级公告」与 15 场已结算活动 1:1 对应的 `activity_summary` 复盘总结整合为「公告与总结」中心。
   - **Gitee 部署与工程规范**：完善 `.gitignore`、`backend/.env` 配置引导与 `README.md` 单遍导入部署说明。
2. **非学院宣传官网定位隔离**：
   - 所有公开科研基地与校历仅作为空间与时间锚点，全部业务工单重构为致真楼 1015 导师盒饭交流会、致腾楼 223 实验答疑夜、元平体育馆羽毛球约球、沧海宿舍安全自查与南山校友工位小规模参访等内部日常班务。

---

### 重点 5：数据库内核提质、零敏感学业隐私设计与死代码清理

1. **数据库内核与零敏感学业架构（`class_affairs_db`）**：
   - **24 张 BCNF 物理表 · 4,014 行全非空数据** · **46 条外键**（`0` 孤儿记录） · **8 个复合索引**（含新增非主外键索引 `idx_activity_status_endtime`）。
   - **4 个显式列名视图** · **15 个触发器**（11 核心风控与防删防篡改触发器 + 4 个 JSON CDC 触发器） · **5 个存储过程** · **2 个存储函数** · **1 个定时调度事件** · **3 类数据库原生 RBAC 角色** · **83 条原生 SHA-256 CDC 审计链记录**。
   - **100% 零敏感学业隐私保护**：彻底移除旧版敏感学业字段，在 `award_candidate` 改为代表性实绩项数 `milestone_count`（`0 <= milestone_count <= 20`，v8.0 基准取值 `3–7`），通过 `verify_db_integrity.py` 与 `verify_pd_models.py` 对全库 24 表 112 个文本/JSON 列及 PowerDesigner 模型完成自动化零残留扫描。
2. **死代码清理与逻辑收敛**：
   - **前端冗余清理**：移除 `KernelLabView.vue`、`components/kernel/*`（5 个）、`KernelTelemetryDrawer.vue`、`ShowcaseTourHud.vue`、`AffairsCompassWheel.vue`、`CohortEngagementMatrix.vue`、`DashboardGovernanceGrid.vue`、`DashboardHeroStage.vue`、`dataExportCenter.js`（13 个非登录历史冗余业务/内核文件约 **`312.24 KB`**）及旧弹窗 `LoginModal.vue`，**共计清理 14 个前端冗余文件（`338,857` 字节 / `330.92 KB`）**。
   - **后端逻辑合并与迁移归档**：抽离公共服务 [`backend/services/finance_summary.py`](../backend/services/finance_summary.py) 合并 `dashboard_auth.py` 与 `finance_budget.py` 中重复的专户查询与三恒等式审计逻辑；将 10 个历史增量迁移 SQL 收敛归档至 [`database/migrations/archive_legacy/`](../database/migrations/archive_legacy/)，主库恢复 `01 -> 02 -> 03` 纯净单遍初始化。

---

### 重点 6：对标优秀开源项目的高级交互实践

| 对标项目 | 落地交互模式与工程组件 | 解决的实际使用痛点 |
| :--- | :--- | :--- |
| **`makeplane/plane`** | `卡片 \| 汇总表` 双视图切换、内联状态徽章（`StatusBadge.vue`）、`/` 页内搜索聚焦（`ActivitiesView.vue`、`NoticesView.vue`、`AnnouncementsView.vue`）与 `Ctrl+K` 分权全局命令面板（`CommandPalette.vue`） | 高密度列表快速检索、跨模块直达且严格按当前角色过滤检索结果 |
| **`twentyhq/twenty`** | `1px` 发丝线分隔台账（`StudentAffairsRecordPanel.vue`）与右侧主从滑出抽屉（`BaseDrawer.vue`、`ActivityDetailDrawer.vue` `660px`、`FinanceVoucherDrawer.vue`、`StudentDossierDrawer.vue` `680px`） | 外层卡片保持克制简洁，点击即在抽屉内展开报销票据、活动明细与 5 维档案 |
| **`calcom`** | 深大校历周次月格联动面板（`ClassScheduleCalendarPanel.vue`）与标准 `.ics` 日程文件导出（`icsCalendar.js`） | 活动与校历节点直观对照，一键导入手机/电脑系统日历 |
| **`shadcn-ui`** | 语义化 CSS 变量分层（`tokens.css`）、WAI-ARIA 对话框与抽屉焦点陷阱（`BaseModal.vue` / `BaseDrawer.vue`）、非侵入式 Toast（`AppToastStack.vue`）与滑轨 Tabs（`EditorialTabs.vue`） | 键盘可达性闭环、焦点自动恢复与零闪烁主题一致性 |
| **财务与凭证工程细节** | 等宽数字对齐（`JetBrains Mono` + `tabular-nums`）、防公式注入 UTF-8 BOM Excel CSV 导出（`financeExport.js`，转义 `= + - @ \t \r`）、A4 印刷对账单与带 21×21 防伪二维码的官方实践成绩单（`TranscriptVerifyModal.vue`、`svgQrGenerator.js`） | 消除 Windows Excel 中文乱码与公式注入风险，输出可打印存档的纸质级凭证 |

---

## 二、第 01 轮至第 20 轮（80 子代理）分轮次执行台账

| 轮次 | 阶段重心 | 子代理 1 (`A1`) | 子代理 2 (`A2`) | 子代理 3 (`A3`) | 子代理 4 (`A4`) |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **Round 01** | 全栈盘点与边界设计 | 审计 `v7.0.0` 前端页面与路由 RBAC 越权面 | 核查 `Lab 04` + `选题 07` 功能覆盖缺口 | 盘点后端路由重复代码与接口响应漏字段 | 制定 `80/15/5` 退饱和设计令牌与三方徽标方案 |
| **Round 02** | 数据库内核升级 | `01_schema_tables.sql` 移除旧版敏感学业字段，改设 `milestone_count` | 新增非主外键复合索引 `idx_activity_status_endtime` | `02_views_triggers_procs.sql` 新增 `fn_budget_remaining_quota` 与 `fn_notice_confirm_rate` | 新增 `trg_before_activity_delete`、`sp_auto_close_expired_activities` 与 `evt_auto_close_expired_activities` |
| **Round 03** | 数据溯源与三届种子重构 | 校对 2024/2025/2026 三届 171 名真实学号、姓名与 6 条异动 | 爬取核验 `bdsc.szu.edu.cn` 与 `ai.szu.edu.cn` 58 位教职工档案 | 重构 `scripts/seed_builder/` 生成 24 表 4,014 行内部班务基准数据 | 校验三专户账务恒等式（`2230.00 / 4740.00 / 3860.00`）与 83 条 CDC 哈希链 |
| **Round 04** | 迁移归档与内核校验升级 | 归档 10 份历史增量迁移 SQL 至 `database/migrations/archive_legacy/` | 编写 `database/migrations/README.md` 单遍建库规范 | 升级 `database/verify_db_integrity.py` 覆盖函数、事件与 8 类违禁词扫描 | 扩展 12 项沙盒回滚测试（含 `TEST 11` 活动防删与 `TEST 12` 过期自动关停） |
| **Round 05** | 后端架构收敛与认证加固 | 抽离公共服务 `backend/services/finance_summary.py` 消除重复 SQL | 完善 `backend/auth.py` HS256 JWT 鉴权与三角色 RBAC 守卫 | 实现 `POST /api/auth/register` 学籍激活与 400/409 校验 | 加固 `backend/utils.py` 零敏感字段脱敏与参数校验 |
| **Round 06** | 后端活动与财务路由精修 | `activities_checkin.py` 补全 `POST/PUT/DELETE` 活动 CRUD 闭环 | 接入活动列表入口 `_auto_close_expired_activities_safely()` 惰性自动关闭 | `finance_budget.py` 对接 `fn_budget_remaining_quota` 与 `finance_summary` 服务 | 严格隔离学生 `view_scope=STUDENT_APPLY` 财务视图响应字段 |
| **Round 07** | 后端治理、年鉴与检索防线 | `affairs_governance.py` 补全通知/公告完整 `PUT/DELETE` 与 `fn_notice_confirm_rate` | 彻底清除评优与候选项接口敏感学业字段，输出 `milestone_count` | `chronicle_dossier.py` 封堵跨人/跨届越权访问（HTTP 403） | `kernel_lab.py` `/api/kernel/search` 实施角色分级过滤（学生隐藏预算与他人民主/财务命中） |
| **Round 08** | 视觉令牌体系与徽标重塑 | 编写 `frontend/src/styles/tokens.css` 落地 `80/15/5` 退饱和色阶 | 重构 `design-system.css` 清除霓虹色与硬偏移阴影，确立 `0px` 直角规范 | 优化 `SzuJointBrand.vue` 与 `brandMeta.js` 实现三方原色透明徽标 | 统一 `useMotion.js` `cubic-bezier(0.22,1,0.36,1)` 与 `prefers-reduced-motion` |
| **Round 09** | 报头架构与三套专属工作台 | 重构 `App.vue` 82px 报头，完成 `1440px/1280px` 零裁切多断点响应式适配 | 开发学生专属 `StudentWorkbench.vue`（个人视角隔离） | 开发班委专属 `CommitteeWorkbench.vue`（含掩码后 8 列事务总表） | 开发教师专属 `TeacherWorkbench.vue`（支持三届一键瞬切） |
| **Round 10** | 门户注册与深大实景画廊 | 升级 `WelcomePortalView.vue` 分身份两步登录与新生学籍激活表单 | 精修 `ConchSpiralGallery.vue` 对数螺旋动画与全屏高清灯箱 | 核对 `szuCampusPhotos.js` 与 `frontend/public/branding/campus/` 12 张三校区实景图 | 完成欢迎页登录态隔离，未登录零加载受保护业务模块 |
| **Round 11** | 活动与电子入场券精修 | 重构 `ActivitiesView.vue` `卡片 \| 汇总表` 双视图与 `/` 搜索快捷键 | 打磨 `ActivityDetailDrawer.vue`（`660px`）承载深度详情与预算挂靠 | 优化 `ActivityFormModals.vue` 新建/编辑/删除完整交互与触发器友好提示 | 升级 `ActivityPassModal.vue` 建筑票根落印动效与 `icsCalendar.js` 导出 |
| **Round 12** | 班费三角色严格分离落地 | 新建 `StudentFeeApplyWorkspace.vue` 实现学生「班费申请」端完全隔离 | 精修 `FinanceView.vue`、`BudgetMatrixPanel.vue` 与 `ClaimAuditPanel.vue` SoD 边界 | 优化 `FeeRosterPanel.vue`、`LedgerStreamPanel.vue` 与 `FinanceVoucherDrawer.vue` | 加固 `financeExport.js` UTF-8 BOM 与 `= + - @ \t \r` 防公式注入导出 |
| **Round 13** | 通知、请假与楼栋催办协同 | 精修 `NoticesView.vue` 分级签收、`/` 搜索快捷键与未读反半连接穿透 | 优化 `reminderCopy.js` 按沧海社区 `秋瑟/冬筑/春笛/夏筝` 生成礼貌催办文案 | 重构 `LeaveView.vue` 区分学生申请与教师审批（「仅看我指导的学生」） | 统一请假/通知双图表与汇总表切换布局及无障碍焦点控制 |
| **Round 14** | 评优投票与公告总结中心 | 重构 `VotingView.vue` 与 `VotingModals.vue` 对接 `milestone_count` 实绩评审 | 打磨 `CandidateGalleryCard.vue` 与 `BallotRaceTrack.vue` 匿名参投进度 | 升级 `AnnouncementsView.vue` 落地「公告与总结」1:1 复盘归档与增删改查 | 全面清除评优与公告前端残留的学院官网宣传话术与敏感字眼 |
| **Round 15** | 档案年鉴与打印凭证优化 | 升级 `ClassChronicleView.vue` 区分学生「个人档案」与班委/教师「班级年鉴」 | 精修 `StudentDossierDrawer.vue`（`680px`）5 维非敏感能力雷达与权限锁定 | 优化 `EditorialDossierCardModal.vue` 三方联合署名 9:14 个人成长海报 PNG | 完善 `TranscriptVerifyModal.vue` & `svgQrGenerator.js` A4 实践成绩单防伪打印 |
| **Round 16** | 命令面板与全局基础组件 | 升级 `CommandPalette.vue` `Ctrl+K` 跨表分权实时检索与直达 | 加固 `BaseModal.vue` 与 `BaseDrawer.vue` WAI-ARIA `trapTabKey` 焦点陷阱 | 统一 `EditorialTabs.vue`、`StatusBadge.vue`、`EmptyState.vue` 退饱和语义样式 | 统一 ECharts `themePalette.js` 低饱和配色与 `JetBrains Mono` 等宽数字对齐 |
| **Round 17** | 冗余死代码全面清理 | 清理 `KernelLabView.vue`、`components/kernel/*` 等 14 个冗余前端文件（`330.92 KB`） | 清除前端源码 `transition: all` 与遗留高饱和色值引用 | 修复跨组件事件监听清理与异步请求竞态边界 | 重新执行 `npm run build` 验证 Vite 6 生产产物 `frontend/dist/` 零报错 |
| **Round 18** | PowerDesigner 三层模型同步 | 同步 `models/generate_pd_models.py` 至 24 表 257 列、46 外键、8 索引、4 视图 | 重新生成 `IEEE_Class_Affairs_Platform.{cdm,ldm,pdm}` 三层 XML 模型 | 校验三层画布布局间距与零重叠（CDM 24 框 / LDM 24 框 / PDM 28 框） | 运行 `models/verify_pd_models.py` 验证 SQL 跨层 100% 对账与零敏感词 |
| **Round 19** | 文档体系重构与溯源建档 | 编制 `docs/DATA_SOURCES_AND_PROVENANCE.md` 完成 171 生 58 师全量字段溯源 | 撰写 `docs/OPTIMIZATION_20_ROUNDS_REPORT.md`（本文档）沉淀 20 轮全栈台账 | 更新 `docs/UI_DESIGN_SPEC.md`、`README.md` 与 `PowerDesigner` 操作指南 | 同步修订《数据库课程设计报告》与 5 分钟演示逐字演讲稿 |
| **Round 20** | 自动化回归与 `v8.0.0` 封板 | 编写并运行 `scripts/verify_rbac_boundaries.py`（26/26 项全过） | 编写并运行 `scripts/verify_api_workflows.py`（24/24 项全过，零残留） | 执行 `verify_db_integrity.py` 与 `verify_pd_models.py` 终审回归 | 完成全量状态快照核验与 `v8.0.0` 交付封板 |

---

## 三、自动化核验与回归测试命令清单

在项目根目录（`./`）执行以下 4 套一键自动化验证命令（均已在本轮终审中实测 100% 通过）：

```powershell
# 1. 数据库全链路完整性、4,014 行三届对账、83 条 CDC 哈希链、零敏感词与 12 项沙盒回滚测试
#    （若已手动导入 01/02/03 SQL，可追加 --skip-import 直接校验当前库）
python database/verify_db_integrity.py --skip-import

# 2. SAP PowerDesigner 16.7 三层模型（CDM / LDM / PDM）跨层一致性、0 重叠布局与零敏感词审计
python models/verify_pd_models.py

# 3. 3 角色 × 3 年级 API RBAC 越权渗透与隐私边界只读验证（需 FastAPI 已监听 127.0.0.1:8000）
#    实测结果：26/26 assertions PASSED (0 failed)
python scripts/verify_rbac_boundaries.py --base-url http://127.0.0.1:8000

# 4. 学籍注册校验、活动/通知/公告 CRUD、45000 触发器拦截、CDC 审计链与三届账本余额回归验证
#    实测结果：24/24 assertions PASSED (0 failed, 零测试数据残留)
python scripts/verify_api_workflows.py --base-url http://127.0.0.1:8000
```

> 若需重新构建前端静态产物，可在 `frontend/` 目录执行 `npm run build` 输出至 `frontend/dist/`。
