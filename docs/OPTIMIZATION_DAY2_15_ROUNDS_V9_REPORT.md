# Day 2 生产级全栈优化工程总账（15 轮 × 4 子代理 · `v8.0.0 → v9.0.0`）

> **项目名称**：深圳大学 · 人工智能（IEEE 荣誉班）班级事务与活动管理平台  
> **覆盖建制**：2024 级（60 人）、2025 级（62 人）、2026 级（49 人）共 171 名本科生、1 位专职辅导员（`T2024001` 陆承安）及 57 位学业导师（含跨三届导师如 `T2024007` 程砚秋）  
> **迭代规模**：15 轮次 × 4 并行子代理（共计 **60 个专项子代理**），版本由 `v8.0.0` 升级至 **`v9.0.0 Production Release`**  
> **基线底座**：MySQL 8.0.40 InnoDB（24 表 · 4,014 行 · 257 列） · FastAPI + PyMySQL · Vue 3.5 + Vite 6 · SAP PowerDesigner 16.7

---

## 一、核心升级指标总览（`v8.0.0 → v9.0.0`）

| 优化维度 | `v8.0.0` 基线 | `v9.0.0` 生产交付 | 关键工程收益 |
| :--- | :--- | :--- | :--- |
| **数据库内核对象** | 24 表 · 46 FK · 8 索引 · 4 视图 · 15 触发器 · 5 过程 · 2 函数 · 1 事件 | 24 表（257 列）· 46 FK · **12 复合/覆盖索引** · **5 视图（120 列）** · 15 触发器（强化 `FOR UPDATE`）· 5 过程 · **3 函数** · 1 事件 | 补齐导师跨届全景视图与学生出勤率函数，核心高频路径彻底消除全表扫描与多余排序 |
| **查询性能 (`EXPLAIN ANALYZE`)** | `Q04` 全扫 `ALL(ac)` `0.3310 ms`；`Q06` 扫 32 行；`Q07`/`Q09b` 存在 `filesort` | `Q04` `ALL → ref` **`0.1190 ms`（提速 2.78×）**；`Q06` 扫描行 **`-93.8%`**；`Q07`/`Q09b` **零 `filesort`** | 全部 21 条查询耗时稳定在 `0.0003 ~ 1.4600 ms`，详见 [DB_QUERY_PERFORMANCE_REPORT.md](./DB_QUERY_PERFORMANCE_REPORT.md) |
| **PowerDesigner 三层模型** | PDM 28 节点（24 表 + 4 视图）、8 索引 | **PDM 29 节点**（24 表 + 5 视图，120 视图列，12 复合索引）、**画布 0 重叠** | CDM/LDM/PDM 与 MySQL 8.0 DDL 100% 自动对账通过 |
| **认证与 Web 安全防线** | 64 位 SHA-256 摘要，无登录限流与统一安全响应头 | `password_hash VARCHAR(255)` **加盐 `PBKDF2-SHA256` 透明升级** + **`LoginRateLimiter` 429 限流** + **`SecurityHeadersMiddleware`** + **XSS Markdown 清洗** | 兼顾历史种子零中断兼容与生产级抗爆破、防点击劫持、防脚本注入 |
| **并发与 ACID 强一致** | 单线程业务流校验 | **16 线程 ACID 并发压测套件 `5/5` 门禁全通、`0` 死锁（`1213`）** | 高并发抢报、并发多候选投票与并发终审零幻读、零超卖、零脏账 |
| **前端代码架构与质感** | 6 个核心视图单文件 `2,186 ~ 3,167` 行；`Impeccable` 审查 36 项告警 | 6 大视图抽离削减 **`5,403` 行（5,074+ 行，净减 3,562 行）** 为 14 个子组件；**`Impeccable` 告警 `36 → 0`**；WCAG AA 达标 | 零 401 门户冷启动，三角色工作台与六大业务页面信息架构和交互闭环全面升级 |

---

## 二、三大支柱工程落盘明细

### 支柱一：数据库 v9 查询调优、对象扩展与建模同步

1. **执行计划实质跃迁（`scripts/benchmark_explain_v9.py` 实测）**：
   - **`Q04`（`v_award_poll_leaderboard` 评优榜单）**：重构视图窗口与外层谓词语义以触发 MySQL 8.0 Derived Condition Pushdown，`award_candidate` 由全表扫描 `ALL` 跃升为唯一索引 `ref(uk_poll_stu)`，扫描行数由 `38 → 14`（`-63.2%`），执行耗时由 **`0.3310 ms → 0.1190 ms`（降低 `64.0%`，提速 `2.78×`）**。
   - **4 个新增复合/覆盖索引精准落地**：
     - `idx_fee_payment_batch_status (batch_id, pay_status, student_id)`：支撑班费未缴名单查询 `Q06` 启用 ICP，扫描行数 **`32 → 2`（`-93.8%`）**，耗时 `0.0158 ms`。
     - `idx_expense_claim_status_created (audit_status, created_at DESC, budget_id)`：驱动待审报销列表 `Q07`，彻底消除 **`Using filesort`（`YES → NO`）** 与临时表。
     - `idx_student_mentor_status_class_pts (mentor_teacher_id, account_status, class_id, activity_points DESC)`：将导师单表查询 `Q09b` 升级为覆盖索引，直接消除 **`Using filesort`（`YES → NO`）**，并同步加速 `Q08b`、`Q09` 与 `Q13`。
     - `idx_award_vote_voter_cand (voter_student_id, candidate_id)`：消除投票统计 `Q10` 临时表（`using_temporary: True → False`），并加速个人已投票记录与限额查重。
2. **第 5 个显式视图与第 3 个存储函数**：
   - **新增视图 `v_mentor_mentee_overview`**：显式枚举全部输出列（5 个视图累计 **120 视图列**，零 `SELECT *`），串联三届学籍、导师配对、活动报名、已结算签到、请假、未读通知与待缴班费，严格贯彻零敏感学业成绩隐私底线；按导师查询 `Q13` 仅耗时 `0.3630 ms`。
   - **新增存储函数 `fn_student_attendance_rate(student_id)`**：统一核算学生在已报名且已结算（`SETTLED`）签到场次中的出勤率百分比（`0.00 ~ 100.00`），`Q14` 根算子实测 `0.0003 ms`，直接赋能个人工作台出勤率环与学业导师看板。
3. **SAP PowerDesigner 16.7 同步与零重叠审计**：
   - 同步更新 `models/generate_pd_models.py` 与 `models/IEEE_Class_Affairs_Platform.{cdm,ldm,pdm}`：PDM 完整纳入 24 张物理表（257 列，含 `password_hash VARCHAR(255)`）、46 条外键、12 个复合索引及 5 个显式列视图（120 列），**29 个画布节点实现 `0` 重叠排布**，全项通过 `models/verify_pd_models.py` 自动化核验。

---

### 支柱二：安全体系加固与 16 线程 ACID 并发防线

1. **加盐 `PBKDF2-SHA256` 认证与平滑迁移**：
   - 将 `student.password_hash` 与 `teacher.password_hash` 统一扩容为 `VARCHAR(255)`；`backend/auth.py` 默认采用 16 字节随机盐 + `120,000` 次迭代 `pbkdf2_sha256` 存储新密码，同时使用常量时间 `hmac.compare_digest` 兼容种子库中的历史 64 位 SHA-256 摘要，用户首次成功登录时自动在库内完成无感升级（`needs_password_rehash`）。
2. **防爆破限流、安全响应头与 XSS 清洗**：
   - **登录 `429` 守卫**：新增 [`backend/services/rate_limit.py`](../backend/services/rate_limit.py) 实现线程安全的 `LoginRateLimiter`，按 `(account, client_ip)` 维度实施 60 秒 8 次失败滑动窗口拦截，超限返回 HTTP `429 Too Many Requests` 与标准 `Retry-After` 响应头，登录成功即清空失败桶。
   - **安全响应头中间件**：[`backend/main.py`](../backend/main.py) 注册零缓冲 ASGI `SecurityHeadersMiddleware`，全站统一注入 `X-Content-Type-Options: nosniff`、`X-Frame-Options: SAMEORIGIN`、`Referrer-Policy: strict-origin-when-cross-origin`。
   - **服务层解耦瘦身**：抽离 `backend/services/kernel_audit.py` 与 `backend/services/chronicle_service.py`，将巨型路由 `kernel_lab.py` 缩减 `2,097` 行、`chronicle_dossier.py` 缩减 `440` 行。
   - **纯净 Markdown 防 XSS 渲染**：重构 [`frontend/src/utils/markdown.js`](../frontend/src/utils/markdown.js)，执行全链路 HTML 实体转义、链接协议白名单校验（仅放行 `http/https/mailto/站内路径/锚点`）与围栏代码块隔离，杜绝通知与公告正文脚本注入。
3. **触发器并发锁强化与 16 线程 ACID 压力测试（`scripts/verify_concurrency_acid.py`）**：
   - 在 `trg_before_award_vote_insert` 中对 `student` 行施加 `FOR UPDATE` 串行化单人并发多候选投票，堵死 InnoDB `REPEATABLE READ` 下的跨候选超票幻读窗口；在 `trg_before_expense_claim_approve` 中对 `fund_budget` 与 `class_fund_account` 加 `FOR UPDATE` 锁杜绝并发重复终审；4 个 CDC 触发器对哈希链尾记录加 `FOR UPDATE` 锁避免并发分叉；报名与退报链路统一 `activity -> activity_registration` 锁顺序。
   - 新增 16 线程并发压测脚本并实现 **`5/5` 门禁 100% 通过且 `0` 死锁（`MySQL 1213`）**：
     - **Gate A（16 线程最后 1 席抢报）**：`Barrier(16)` 并发调用 `sp_register_activity_safe`，实测恰好 `1` 成功、`15` 条 `1644` 拦截、`0` 死锁，库存严格等于 `1`。
     - **Gate B（6 线程并发超票防幻读）**：同一学生并发投向 6 名候选人（上限 2 票），实测恰好 `2` 成功、`4` 条 `1644` 拦截、`0` 死锁。
     - **Gate C（8 线程并发重复审批）**：辅导员 `T2024001` 并发 POST 已审批报销单，实测 `8/8` 拦截（`409`/`400`）、`0` 次 `200`/`500`、CDC 审计链稳定在 `83` 条。
     - **Gate D（12 线程报/退混合死锁压测）**：6 线程抢报 + 6 线程退报并发交错，`0` 次死锁，人数计数严格一致。
     - **Gate E（压测后零污染校验）**：全库 24 表恢复精确 `4,014` 行、CDC `83` 条、三届专户余额严格恒等于 `2230.00 / 4740.00 / 3860.00`。

---

### 支柱三：前端模块化重构、`Impeccable` 零告警与角色专属 UX 跃升

1. **架构去臃肿与设计质量闭环**：
   - **6 大单体视图拆解**：累计抽离削减 **`5,403` 行代码（5,074+ 行，纳入新特性后仍净减 `3,562` 行）**，沉淀为 **14 个高内聚子组件**（涵盖活动日程/汇总/指标、公告表单/总结、班费现金流/对账核验、请假分析/表单、通知图表/弹窗、评优候选对比/归档/校验）及通用 `SkeletonLoader.vue` 骨架屏。
   - **`Impeccable` 审查告警 `36 → 0`**：系统性修复对比度（全面达标 WCAG AA）、冗余过渡属性、布局截断与响应式断点问题；重构 `App.vue` 与 `WelcomePortalView.vue` 启动鉴权时序，实现**未登录态访问门户零 HTTP `401` 控制台红字**。
2. **三角色工作台精准分化**：
   - **`StudentWorkbench.vue`**：新增**学业导师专属结对信息卡**与基于 `fn_student_attendance_rate` 的 **SVG 环形出勤率仪表**，一眼掌握个人导师联络与考勤健康度。
   - **`TeacherWorkbench.vue`**：自动识别专职辅导员（`T2024001`）与学业导师（如 `T2024007` 程砚秋，跨 2024/2025/2026 指导 5 名学生）——辅导员呈现**三届纵览对比条**全局统筹，学业导师直接呈现基于 `v_mentor_mentee_overview` 的**跨三届指导学生专属名册**。
   - **`CommitteeWorkbench.vue`**：新增**一键催办侧滑抽屉**，将待签收通知与待跟进班务集中聚合，缩短班委日常督办路径。
3. **六大核心业务模块交互升级**：
   - **`ActivitiesView.vue`**：新增**日程时间线视图（`ActivityAgendaTimeline.vue`）**、**实时活动倒计时**与**批量 `.ics` 日程导出**（`icsCalendar.js`），兼顾单场入场券与全学期日程同步。
   - **`FinanceView.vue`**：新增**月度现金流趋势图（`MonthlyCashflowChart.vue`）**、**筛选条件实时收支小计**与**三账恒等核验弹窗（`LedgerAuditVerifyModal.vue`）**，让阳光账本更易审计。
   - **`NoticesView.vue`**：升级为**主从分栏阅读模式（Master-Detail Split-Pane）**，左侧快速筛选检索、右侧即时阅读正文与签收，无需频繁弹窗跳出。
   - **`LeaveView.vue`**：智能关联请假时段与学生已报名活动，自动标注**活动冲突提醒徽章**，并在表单与分析栏清晰提示辅导员与学生。
   - **`VotingView.vue`**：新增完全符合零敏感学业成绩隐私规范的**候选人横向对比抽屉（`CandidateCompareDrawer.vue`）**，仅基于实绩项数 `milestone_count`、科研竞赛与服务亮点并排比对，并配套 `PollIntegrityVerifyPanel.vue` 完整性核验面板。

---

## 三、Day 2 第 01 轮至第 15 轮（60 子代理）执行台账

| 轮次 | 阶段重心 | 子代理 1 (`A1`) | 子代理 2 (`A2`) | 子代理 3 (`A3`) | 子代理 4 (`A4`) |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **Round 01** | 全栈诊断与性能基线采集 | 采集 MySQL 8.0 19 条核心 SQL `EXPLAIN ANALYZE` 性能基线 | 审查数据库锁粒度、幻读与并发死锁风险面 | 审计后端密码存储、限流、安全头与路由臃肿度 | 运行前端 `Impeccable` 与 WCAG AA 全量体检（定位 36 项告警与 6 大单体视图） |
| **Round 02** | 数据库 v9 索引与视图/函数升级 | `01_schema_tables.sql` 新增 4 个高频复合/覆盖索引（8 → 12）与 `password_hash VARCHAR(255)` | `02_views_triggers_procs.sql` 新增第 5 视图 `v_mentor_mentee_overview`（120 视图列） | 新增第 3 存储函数 `fn_student_attendance_rate` 并优化 `v_award_poll_leaderboard` 谓词下推 | 升级 `verify_db_integrity.py` 适配 12 索引、5 视图与 3 函数全量校验 |
| **Round 03** | 触发器并发锁与防幻读加固 | `trg_before_award_vote_insert` 增加 `student FOR UPDATE` 堵死并发超票幻读 | `trg_before_expense_claim_approve` 增加预算/专户 `FOR UPDATE` 拦截并发重审 | 4 个 CDC 触发器增加链尾 `FOR UPDATE` 锁防并发哈希分叉 | 统一 `sp_register_activity_safe` 与退报接口锁序（`activity → registration`）防死锁 |
| **Round 04** | 安全认证、限流与响应头加固 | `backend/auth.py` 实现 16 字节盐 `PBKDF2-SHA256`（120k 迭代）与历史摘要透明升级 | 新建 `backend/services/rate_limit.py` 落地 `LoginRateLimiter`（60s/8 次 HTTP `429`） | `backend/main.py` 注入零缓冲 ASGI `SecurityHeadersMiddleware` 安全响应头 | `frontend/src/utils/markdown.js` 强化防 XSS 实体转义与协议白名单 |
| **Round 05** | 后端服务层抽离与接口增强 | 抽离 `backend/services/kernel_audit.py`，`kernel_lab.py` 瘦身 `2,097` 行 | 抽离 `backend/services/chronicle_service.py`，`chronicle_dossier.py` 瘦身 `440` 行 | `dashboard_auth.py` 接入 `v_mentor_mentee_overview` 与 `fn_student_attendance_rate` | 完善请假活动冲突检测、月度现金流聚合与批量 `.ics` 数据支撑 |
| **Round 06** | 零 401 启动与工作台角色跃升 | 修复 `App.vue` / `WelcomePortalView.vue` 冷启动时序，实现未登录零 401 报错 | `StudentWorkbench.vue` 落地学业导师结对卡与 SVG 环形出勤率仪表 | `TeacherWorkbench.vue` 区分辅导员三届对比条与导师跨三届名册视图 | `CommitteeWorkbench.vue` 落地未签收/待办一键催办侧滑抽屉 |
| **Round 07** | 活动与班费单体视图拆解升级 | `ActivitiesView.vue` 抽离 `ActivityAgendaTimeline` / `SummaryTable` / `TelemetrySection` | 落地活动日程时间线、实时倒计时与批量 `.ics` 导出（`icsCalendar.js`） | `FinanceView.vue` 抽离 `MonthlyCashflowChart` 与 `LedgerAuditVerifyModal` | 实现班费筛选维度实时收支小计与三账核验交互闭环 |
| **Round 08** | 通知、请假单体视图拆解升级 | `NoticesView.vue` 升级为主从分栏阅读模式（Master-Detail Split-Pane） | 抽离 `NoticeConfirmCharts.vue` 与 `NoticeModals.vue` 精简主视图 | `LeaveView.vue` 抽离 `LeaveAnalyticsBanner.vue` 与 `LeaveFormModals.vue` | 落地请假与已报活动时段冲突自动感知徽章 |
| **Round 09** | 评优与公告单体视图拆解升级 | `VotingView.vue` 抽离 `CandidateCompareDrawer` / `PollArchiveSection` / `PollIntegrityVerifyPanel` | 落地零敏感指标候选人横向对比抽屉（严格对齐 `milestone_count`） | `AnnouncementsView.vue` 抽离 `ActivitySummarySection` 与 `AnnouncementFormModals` | 全站接入 `SkeletonLoader.vue` 统一加载骨架屏状态 |
| **Round 10** | 视觉精修与 WCAG AA 零告警 | 逐项清零 `Impeccable` 审查 36 项告警（`36 → 0`） | 校准 `tokens.css` / `design-system.css` 对比度全面达到 WCAG AA 标准 | 统一 ECharts `themePalette.js` 与表格等宽数字对齐细节 | 打磨抽屉/弹窗键盘焦点管理与 `prefers-reduced-motion` 静态降级 |
| **Round 11** | PowerDesigner v9 三层模型同步 | `generate_pd_models.py` 升级至 24 表 257 列、12 复合索引、5 视图 120 列 | 重生成 `IEEE_Class_Affairs_Platform.{cdm,ldm,pdm}` 并优化 29 节点坐标 | 升级 `verify_pd_models.py` 校验 `password_hash VARCHAR(255)` 与新增视图/索引 | 实测 CDM/LDM/PDM 全量 0 重叠、0 敏感词与跨层 100% 一致 |
| **Round 12** | 性能基准脚本与报告落地 | 编写 `scripts/benchmark_explain_v9.py` 采集 21 条查询 JSON/ANALYZE 计划 | 实测验证 `Q04` 2.78× 提速、`Q06` `-93.8%` 扫描行及 `Q07`/`Q09b` 零 `filesort` | 生成量化基准对比报告 `docs/DB_QUERY_PERFORMANCE_REPORT.md` | 核验 `Q13`（导师视图）与 `Q14`（出勤率函数）亚毫秒表现 |
| **Round 13** | 16 线程 ACID 并发压测落地 | 编写 `scripts/verify_concurrency_acid.py` 五大门禁并发压力测试套件 | 实测 16 线程抢报、6 线程防超票与 8 线程防重复终审 100% 达标 | 实测 12 线程报/退交错 `0` 死锁（`1213`）与压测后 `4,014` 行零污染 | 同步扩展 `verify_rbac_boundaries.py` 与 `verify_api_workflows.py` 覆盖 PBKDF2/429/安全头 |
| **Round 14** | 生产构建与端到端实机联调 | 重新构建 `frontend/dist/` 生产静态产物并核验零构建告警 | 重跑 `verify_db_integrity.py`、`verify_pd_models.py` 与 `benchmark_explain_v9.py` | 重跑 `verify_rbac_boundaries.py`、`verify_api_workflows.py` 与 `verify_concurrency_acid.py` | 复查全库 4 账号实机视图、无 401 报错与零敏感词红线 |
| **Round 15** | 最终文档封板与发布归档 | 升级 `README.md` 至 `v9.0.0 Production Release` 并撰写本 15 轮工程总账 | 同步课程设计主报告、UI 规范与 PowerDesigner 操作指南至 v9 精确指标 | 全仓执行最终零敏感词扫描与静态链路检查 | 归档 `v9.0.0` 数据库快照与 Git 里程碑发布准备 |

---

## 四、验收门禁与一键复现命令

```powershell
# 1. 数据库 v9 完整性与沙盒回滚核验（24 表 / 4,014 行 / 46 FK / 12 索引 / 5 视图 / 15 触发器 / 5 过程 / 3 函数 / 83 CDC）
python database/verify_db_integrity.py

# 2. PowerDesigner 16.7 三层模型与 PDM 29 节点 0 重叠核验
python models/verify_pd_models.py

# 3. 性能基准对比（EXPLAIN FORMAT=JSON + EXPLAIN ANALYZE 21 条查询）
python scripts/benchmark_explain_v9.py

# 4. 以下 3 套需保持 FastAPI 服务监听 http://127.0.0.1:8000
python scripts/verify_rbac_boundaries.py --base-url http://127.0.0.1:8000
python scripts/verify_api_workflows.py --base-url http://127.0.0.1:8000
python scripts/verify_concurrency_acid.py --base-url http://127.0.0.1:8000
```
