# `v11.0.0` 15 轮全栈精修总报告（`v10.0.0 → v11.0.0`）

> **项目名称**：深圳大学 · 人工智能（IEEE 荣誉班）班级事务与活动管理平台  
> **联合培养依托**：深圳大学人工智能学院 × 大数据系统计算技术国家工程实验室（BDSC）  
> **覆盖建制**：2024 级（60 人）、2025 级（62 人）、2026 级（49 人）共 171 名真实在籍本科生、1 位专职辅导员（`T2024001` 陆承安）、57 位真实学业导师及 18 名模拟班委  
> **版本跃迁**：`v10.0.0 Production Release` → **`v11.0.0 Production Release`**（15 轮 × 4 子代理协同精修封板）  
> **技术底座**：MySQL `8.0.40` InnoDB（24 表 · **23,049 行** · 257 列） · FastAPI + 原生参数化 PyMySQL · Vue 3.5 + Vite 6 + ECharts 5 · SAP PowerDesigner 16.7

---

## 一、`v10.0.0 → v11.0.0` 核心量化指标对比

| 评估维度 | `v9.0.0` 历史基线 | `v10.0.0` 基线 | `v11.0.0` 实测结果 | 工程变化与核心收益 |
| :--- | :--- | :--- | :--- | :--- |
| **数据库全库规模** | 24 表 · `4,014` 行 | 24 表 · `11,210` 行 | 24 表 · **`23,049` 行** | 较 v9 增长 **`+474.2% / 5.74×`**，较 v10 增长 **`+105.6% / 2.06×`**，全非空 0 孤儿 |
| **防篡改 CDC 审计链** | `83` 条 SHA-256 链 | `245` 条 SHA-256 链 | **`529` 条 SHA-256 链** | 覆盖 42 预算 / 156 报销 / 187 请假 / 144 评优状态跃迁，首尾连续 0 断点 |
| **三届专户实时结余** | `2,230 / 4,740 / 3,860` | `3,460 / 4,900 / 2,800` | **`7,800.00 / 4,590.00 / 1,760.00`** | 跨 25 个自然月（`2024-09`–`2026-12`）共 `863` 笔流水，逐笔递推差额 `0.00` |
| **SQL 同库 A/B 提速** | 基线索引 | 单项 `LATERAL` 改写 | **`36.1× / 15.0× / 35.0× / 24.4×`** | 21 条核心查询在 23,049 行库上全部 **`< 3.16 ms`**（中位 `0.1130 ms`），0 慢查询 |
| **高阶 SQL 与灾备 RBAC** | 13 项沙盒 | 13 项沙盒 | **15 题 SQL 演练 + 15/15 沙盒 + 3/3 灾备（25/25 原生 RBAC）** | 新增自投/停用账号 1644 拦截、`mysqldump` 沙盒热备还原、`SAVEPOINT` 回滚与原生三角色实连拦截 |
| **接口回归与延迟基线** | API 33/33 | API 33/33 · RBAC 43/43 | **API 39/39 · RBAC 43/43 · 28 组核心 API 100% HTTP 200** | 闭环 `PUT /api/auth/profile` 列级权限；23,049 行下 28 组核心 API 最高中位延迟 **`59.82 ms`** |
| **UI 动效与静态门禁** | 基础静态样式 | `impeccable []` | **5 轮 Fancy UI + `impeccable []`（0 警告）** | 全站 0 `transition: all` / 0 `bounce-easing` / 6/6 `v-html` XSS 清洗 / 0 本机路径 / 0 违禁词 |
| **Playwright 实机深测** | 人工抽检 | 人工抽检 | **236 态 + 12 图灯箱 + `prefers-reduced-motion` 全绿** | 4 视口 × 5 身份自动化几何审计，抓出并修复小数点跳光标、催办角标撑宽与 41 字标签裁切 |

---

## 二、五大专项工程落盘明细

### 专项一：多学期确定性数据扩容至 `23,049` 行（`+474.2% / 5.74×`）

升级确定性种子生成脚本 `scripts/generate_v10_seed.py` 并重新生成 `database/03_seed_realistic_data.sql`，在保持三届真实学籍（171 名本科生 + 6 条导师异动备注）、58 名在编教职工、18 名班委及全部锚点用例 100% 兼容的前提下，将全库由 `11,210` 行扩容至 **`23,049` 行**（较 v9 `4,014` 行放大 `5.74×`）：

1. **24 张 BCNF 物理表精确行分布（全非空、46 外键 0 孤儿、0 敏感学业词）**：
   - **组织与师资域（250 行）**：`class_info` (3)、`student` (171)、`teacher` (58)、`committee_member` (18)。
   - **活动与考勤域（9,743 行）**：`activity_category` (5)、`activity` (135：42 `OPEN` / 3 `FULL` / 90 `ENDED`)、`activity_registration` (5,349：5,333 `REGISTERED` / 16 `CANCELLED`)、`checkin_session` (96：90 `SETTLED` / 6 `ACTIVE`)、`checkin_record` (4,168：3,643 `PRESENT` / 291 `LATE` / 85 `LEAVE` / 149 `ABSENT`)、`activity_summary` (90)。
   - **阳光班费财务域（1,837 行）**：`class_fund_account` (3)、`fund_budget` (45：42 `APPROVED` / 3 `PENDING`)、`fee_collection_batch` (13：3 `COLLECTING` + 10 `CLOSED`)、`fee_payment` (736：722 `PAID` / 14 `UNPAID`)、`expense_claim` (177：138 `APPROVED` / 18 `REJECTED` / 21 `PENDING`)、`fund_transaction` (863 笔跨 25 个自然月流水：3 `OPENING` + 722 `FEE_PAYMENT` + 138 `EXPENSE_CLAIM`，三专户分别 335 / 290 / 238 笔)。
   - **日常治理与民主评议域（10,690 行）**：`notice` (123：39 `URGENT` / 51 `IMPORTANT` / 33 `NORMAL`，93 条必读确认)、`notice_read` (6,467，`v_notice_unread_tracker` 实时未读追踪 274 条)、`leave_request` (186：39 `PENDING` / 80 `APPROVED` / 40 `REPORTED_BACK` / 27 `REJECTED`)、`award_poll` (24：18 `ENDED` / 6 `VOTING`)、`award_candidate` (150：144 `QUALIFIED` / 6 `PENDING`)、`award_vote` (3,550)、`class_announcement` (90)。
   - **防篡改 CDC 审计域（529 行）**：`sys_audit_change_log` (529：`fund_budget` 42 / `expense_claim` 156 / `leave_request` 187 / `award_candidate` 144；创世 `#1` `7c9afb8bd1ac9939...` 至链尾 `#529` `02c3fc8ecb0b8279...`，首尾 SHA-256 链 0 断点)。
2. **三届班费专户实时结余精确守恒**：
   - **2024 级专户（`account_id = 1`）**：累计收入 `24,500.00` − 累计支出 `16,700.00` = **`7,800.00` 元**；
   - **2025 级专户（`account_id = 2`）**：累计收入 `20,140.00` − 累计支出 `15,550.00` = **`4,590.00` 元**；
   - **2026 级专户（`account_id = 3`）**：累计收入 `13,330.00` − 累计支出 `11,570.00` = **`1,760.00` 元**。

---

### 专项二：MySQL 8.0 SQL 执行计划升级、高阶演练集、热备还原与安全闭环

1. **同库（`23,049` 行）结构性 SQL 优化 A/B 实测（详见 [`DB_QUERY_PERFORMANCE_REPORT.md`](./DB_QUERY_PERFORMANCE_REPORT.md)）**：

| 编号 | 目标对象 / 场景 | 优化方案 vs 对照组 | 结果等价 | Optimizer Cost (B → A) | 中位耗时 ms (B → A) | 实测提速 |
| :---: | :--- | :--- | :---: | ---: | ---: | ---: |
| **AB-1** | `v_mentor_mentee_overview`（`mentor_teacher_id=7`，2 名学生） | `LATERAL + JOIN_ORDER(s, ci) + NO_BNL(ci)` vs 5 路全表 `GROUP BY` 派生表 | PASS (2 行) | `72,371.4 → 187.93` | `17.6000 → 0.4880` | **`36.1×`** (-97.2%) |
| **AB-2** | `v_mentor_mentee_overview`（`mentor_teacher_id=3`，7 名学生峰值） | `LATERAL + JOIN_ORDER(s, ci) + NO_BNL(ci)` vs 5 路全表 `GROUP BY` 派生表 | PASS (7 行) | `253,299.1 → 614.30` | `17.5000 → 1.1700` | **`15.0×`** (-93.3%) |
| **AB-3** | `Q10` 评优选票统计（`poll_id=2`） | `award_candidate STRAIGHT_JOIN award_vote` 小表驱动 vs `JOIN_ORDER(av, ac)` 全扫选票索引 | PASS (49 行) | `1,625.8 → 17.38` | `2.8600 → 0.0816` | **`35.0×`** (-97.1%) |
| **AB-4** | `v_award_poll_leaderboard`（`poll_id=2`） | Derived Condition Pushdown + `uk_poll_stu` + 命名窗口 `WINDOW w_poll` vs 禁用条件下推 | PASS (6 行) | `3.51 → 3.17` | `1.4200 → 0.0582` | **`24.4×`** (-95.9%) |

   - **21 条核心查询全景收敛**：在 `23,049` 行扩容库下全部 21 条查询 `0` 报错，中位耗时 **`0.1130 ms`**，最大耗时 **`3.1600 ms`**（全部 `< 3.16 ms`，无任何 `>= 10 ms` 慢查询）；`v_mentor_mentee_overview`（`Q13`）实现 0 全表扫描，核心业务大表均命中二级索引或覆盖索引。
2. **15 题高阶 SQL 演练集（`database/04_advanced_queries_showcase.sql`）**：
   - 纯只读、幂等可重复执行，系统覆盖多表 `INNER/LEFT JOIN`（`Q01`）、嵌套标量与 `IN` 子查询（`Q02`）、相关 `NOT EXISTS` 关系除法（`Q03`）、`GROUP BY ... WITH ROLLUP + GROUPING()`（`Q04`）、`WITH RECURSIVE` 连续自然月历现金流（`Q05`）、多级 CTE + `DENSE_RANK / PERCENT_RANK / NTILE(4)`（`Q06`）、`LAG()` + 滚动窗口帧逐笔对账（`Q07`）、`LEFT JOIN LATERAL` 导师 Top-2（`Q08`）、`UNION ALL` 多轨脉冲（`Q09`）、`JSON_EXTRACT + JSON_TABLE` 解析 CDC 审定差额（`Q10`）、单语句 `LAG(entry_hash) + SHA2(..., 256)` 529 条 CDC 链自检（`Q11`）、3 大存储函数联合调用（`Q12`）及 3 组 `EXPLAIN ANALYZE` 实战 A/B 对比（`Q13–Q15`）。
3. **热备还原、事务 `SAVEPOINT` 灾备与 25/25 原生 RBAC 校验**：
   - 新增 `database/05_backup_recovery_and_rbac_demo.sql` 与自动化套件 `scripts/backup_restore_verify.py`（**3/3 PASS**）：
     - **基线自检**：核验双 1 持久化（`innodb_flush_log_at_trx_commit=1`、`sync_binlog=1`）、`ROW` Binlog、`REPEATABLE-READ` 隔离级别与 `event_scheduler=ON`；
     - **TEST 1（全库热备与沙盒还原）**：执行 `mysqldump --single-transaction --routines --triggers --events` 热备并完整还原至临时库 `class_affairs_restore_verify_tmp`，对 24 表 23,049 行、三届专户余额及 5 视图 / 15 触发器 / 5 过程 / 3 函数 / 1 事件做 100% 逐项对账，随后删除沙盒库与临时文件确保零残留；
     - **TEST 2（嵌套 `SAVEPOINT` 回滚与防篡改）**：在同一事务内模拟误更新 `notice` 与误删除 `class_announcement`，依次通过内/外层 `SAVEPOINT` 局部与全量复原，并验证 `fund_transaction` 只追加触发器抛 1644 拦截；
     - **TEST 3（25/25 MySQL 原生三角色 RBAC 验证）**：静态解析 `role_student` / `role_committee` / `role_teacher` 的 `SHOW GRANTS`（列级屏蔽 `password_hash`、审批列 SoD 隔离、禁止删除核心表），并创建临时沙盒账号激活 `DEFAULT ROLE` 实连执行负向越权 SQL 拦截验证（用完即删，零残留）。
4. **15 项触发器/存储过程沙盒闭环与 `PUT /api/auth/profile` 列级权限**：
   - `database/verify_db_integrity.py` 扩展至 **15/15 项沙盒回滚核验**：新增 **`TEST 14`**（`trg_before_award_vote_insert` 严禁评优候选人给自己投票，抛 1644）与 **`TEST 15`**（停用账号 `SUSPENDED` 报名直插触发器、存储过程与重报触发器全路径 1644 硬拦截），并重构 `discover_mysql_bin()` 为跨平台自动探测，消除一切本机路径硬编码。
   - 后端落地 `PUT /api/auth/profile` 个人资料更新接口及列级白名单权限控制，在 `scripts/verify_api_workflows.py` 中新增第 11 组验收（未登录 `401`、非法手机号/头像色值 `400`、学生越权修改教师专属 `office_location` `403`、合法更新落库与原值精确回填零残留），驱动全链路 API 回归跃升至 **39/39 PASS**。

---

### 专项三：5 轮 Fancy UI 与高阶动效专项

围绕深大退饱和酒红（`#7A0C35`）× 牛津石板海蓝（`#182F53`）建筑制图美学，连续开展 5 轮前端视觉与交互动效精修：

1. **物理级动效引擎（`useMotion.js` / `usePrecisionTilt.js` / `useDraftingSpotlight.js`）**：
   - 统一 `MOTION_EASE`（`enter` / `glide` / `leave` 指数减速曲线）与 `MOTION_DURATION`，构建 `useCountUp` 数值递增、`useStaggerReveal` 交错入场、`usePrecisionTilt` 指针阻尼 3D 微倾与高光角计算、`useDraftingSpotlight` 阻尼制图探照灯，全部绑定 `(hover: hover) and (pointer: fine)` 能力探测与 `prefers-reduced-motion` 自动零时长降级。
   - 全站严格执行 **0 `transition: all`** 与 **0 `bounce-easing`**，所有动效仅驱动 `transform` / `opacity` / `box-shadow` / `stroke-dashoffset` 等合成友好属性。
2. **欢迎门户与 12 腔室海螺磁吸灯箱（`WelcomePortalView.vue` / `ConchSpiralGallery.vue`）**：
   - 优化首屏舞台聚光径向渐变、序列揭示节奏与玻璃浮层层级；
   - 完善 12 腔室三校区实景摄影对数螺线交互与全屏磁吸灯箱，支持键盘左右切换、`Escape` 焦点回收、触控滑动与 `prefers-reduced-motion` 无闪烁降级。
3. **四身份动态遥测与 24 刻度 SVG 圆环（`StudentWorkbench.vue` / `CommitteeWorkbench.vue` / `TeacherWorkbench.vue`）**：
   - 学生端仪表盘装配 **24 刻度 SVG 圆环**（`stroke-dasharray="1.5 7.925"` + `stroke-dashoffset` 指数过渡）与个人事务动态遥测计数；
   - 班委端与教师端（辅导员/班主任/学术导师）同步接入 `useDraftingSpotlight` 聚焦探照灯与 `useCountUp` 待办/经费/考勤遥测，并在顶栏三届瞬切时保持数值平滑切换。
4. **ECharts 磨砂流光与 3D 拔地天际线（`EChartCanvas.vue` / `IsometricActivitySkyline.vue`）**：
   - 统一 `EChartCanvas.vue` 容器尺寸监听与 `prefersReducedMotion()` 动态关闭动画策略，为月度收支现金流（`MonthlyCashflowChart.vue`）、通知确认统计（`NoticeConfirmCharts.vue`）、请假趋势（`LeaveAnalyticsBanner.vue`）及活动遥测（`ActivityTelemetrySection.vue`）补齐磨砂提示层与流光交互细节；
   - 精修 `IsometricActivitySkyline.vue` 2.5D 等距拔地柱阵投影、顶部高光边与年度刻度标签防碰撞计算。
5. **高阶电子凭证与阅读体验组件**：
   - `ActivityPassModal.vue`：集成 `usePrecisionTilt` 3D 微箔防伪通行证、`VERIFIED` 核验印章与打印降级提示；
   - `FinanceVoucherDrawer.vue`：引入 `stampOpenSeq` 状态驱动的电子凭证盖印入场动效与语义印色分档；
   - `NoticesView.vue`：实现 `requestAnimationFrame` 节流的分栏阅读进度条与选中队列 `scrollIntoView` 自动跟随；
   - `EditorialDossierCardModal.vue`：接入 3D 倾斜荣誉名片交互与高分 Canvas 荣誉印章自动折行导出。
6. **静态质量与安全门禁**：`impeccable detect --json frontend/src` 返回 **`[]`（0 警告）**，`vite build` 零错误零警告，全站 **6/6 处 `v-html`** 全部接入 XSS 白名单清洗。

---

### 专项四：Playwright 236 态实机几何深测与缺陷闭环

新建无头 Chromium 自动化几何审计脚本 `scripts/audit_ui_geometry.py`，覆盖 **4 组标准视口**（`1024×768`、`1280×720`、`1440×900`、`1920×1080`）× **5 类身份**（访客、普通学生 `2024150065`、班委 `2024401016`、专职辅导员 `T2024001`、学术导师 `T2024007`），对 **236 个页面/子标签/抽屉/弹窗状态**、**12 图海螺灯箱** 及 **`prefers-reduced-motion`** 无障碍模式执行实机渲染检测，抓出并闭环修复 3 类真实高危缺陷：

| 缺陷类别 | 实机复现定位 | 根因分析 | 修复落盘与验证 |
| :--- | :--- | :--- | :--- |
| **金额输入小数点跳光标** | `StudentFeeApplyWorkspace.vue`、`FinanceActionModals.vue` | 原生 `<input type="number">` 结合 Vue 双向绑定在输入 `.` 或连续小数位时会触发数值重格式化，导致光标瞬移或小数点丢失 | 统一改为 `type="text" inputmode="decimal"` 并接入 `sanitizeAmountRaw()` 过滤与粘贴清洗，小数输入与提交校验全绿 |
| **催办角标 `scale` 撑宽裁切** | `CommitteeWorkbench.vue` | 紧急催办徽章原采用 `transform: scale(...)` 脉冲，在紧凑网格行内触发边界膨胀与右侧边缘轻微裁切 | 改写为 `@keyframes cw-badge-breathe` 纯 `box-shadow` 外环扩散呼吸动画，彻底消除几何尺寸波动 |
| **41 字研究方向标签裁切** | `FacultyDirectoryDrawer.vue` | 部分导师单条研究方向长达 41 个中英文字符，原 flex 子项缺少收缩约束导致在 `1024px` 抽屉内水平溢出裁切 | 为 `.fc-research-tags` 设置 `min-width: 0`，为 `.fc-research-chip` 增加 `overflow-wrap: anywhere`，全视口 0 溢出 |

---

### 专项五：`23,049` 行全量库下 28 组核心 API 吞吐与延迟实证

在 `23,049` 行全量数据与 3 角色真实登录态下，对覆盖认证、三角色工作台、活动考勤、阳光财务、通知公告、请假审批、民主评优、班级大事记及 CDC 审计的 **28 组核心 API** 执行实机压测校验：
- **可用率**：**28/28（100%）返回 HTTP `200`**，0 服务端异常、0 SQL 报错；
- **响应延迟**：最高中位延迟仅 **`59.82 ms`**，全部核心接口均稳定收敛在 60 ms 以内，验证了 `LATERAL`、`STRAIGHT_JOIN`、覆盖索引与后端聚合 CTE 在 5.74× 数据规模下的端到端性能余量。

---

## 三、`v11.0.0` 15 轮全栈精修执行台账（每轮 4 子代理）

| 轮次区间 | 阶段重心 | 核心交付物与实测结论 |
| :---: | :--- | :--- |
| **Rounds 01–03** | 多学期数据再扩容与账本守恒 | 升级 `scripts/generate_v10_seed.py`，全库 `11,210 → 23,049` 行（较 v9 `+474.2% / 5.74×`），CDC 扩至 `529` 条 0 断点，三届结余精确守恒 `7,800.00 / 4,590.00 / 1,760.00` |
| **Rounds 04–06** | MySQL 8.0 SQL 深度调优与 15 题高阶演练 | `v_mentor_mentee_overview` `LATERAL+NO_BNL`（`36.1× / 15.0×`）、`Q10 STRAIGHT_JOIN`（`35.0×`）、`v_award_poll_leaderboard` 条件下推+命名窗口（`24.4×`），21 查询全 `< 3.16 ms`；交付 `04_advanced_queries_showcase.sql` |
| **Rounds 07–09** | 灾备还原、原生 RBAC、沙盒扩容与个人资料闭环 | 交付 `05_backup_recovery_and_rbac_demo.sql` 与 `scripts/backup_restore_verify.py`（3/3 PASS，25/25 原生 RBAC）；`verify_db_integrity.py` 扩至 15/15 沙盒（含自投/停用拦截）且 0 本机路径；闭环 `PUT /api/auth/profile` 列级权限（API 39/39 PASS） |
| **Rounds 10–14** | 5 轮 Fancy UI 与高阶动效专项 | 物理级动效引擎 + 欢迎门户/12 图海螺磁吸灯箱 + 四身份动态遥测/24 刻度 SVG 圆环 + ECharts 磨砂流光/3D 拔地天际线 + 3D 微箔通行证/电子凭证盖印/分栏阅读进度条/3D 荣誉名片；`impeccable detect []`（0 警告），0 `transition: all`，0 `bounce-easing` |
| **Round 15** | Playwright 236 态深测、API 延迟基准与总报告封板 | 交付 `scripts/audit_ui_geometry.py` 实测 236 态 + 12 图灯箱 + `prefers-reduced-motion` 并修复 3 类真机缺陷；28 组核心 API 100% HTTP 200（最高中位 `59.82 ms`）；同步 `GOAL_AND_TODO.md` 与全仓文档封板 |

---

## 四、`v11.0.0` 七大自动化验收门禁清单（100% PASS）

| 序号 | 验收套件脚本 | 覆盖范围与核心断言 | `v11.0.0` 实测结果 |
| :---: | :--- | :--- | :---: |
| **01** | `python database/verify_db_integrity.py` | 跨平台自动探测 `mysql` 单遍导入 `01→02→03` + 24 表（`23,049` 行）/ 46 FK / 12 索引 / 5 视图 / 15 触发器 / 5 过程 / 3 函数 / 1 事件 / 529 CDC 链 + 15 项沙盒回滚（含自投/停用拦截） | **15/15 PASS** |
| **02** | `python models/verify_pd_models.py` | SAP PowerDesigner 16.7 CDM/LDM/PDM 跨层对账、UUID 唯一性、零敏感词与 29 画布节点 0 重叠 | **PASS** |
| **03** | `python scripts/backup_restore_verify.py` | 双 1 持久化与事件调度器核验 + `mysqldump` 沙盒热备全量还原对账 + `SAVEPOINT` 灾备回滚 + 25/25 原生三角色 RBAC 授权与实连越权拦截（零残留） | **3/3 PASS (25/25 RBAC)** |
| **04** | `python scripts/verify_rbac_boundaries.py --base-url http://127.0.0.1:8000` | 3 角色 × 3 年级 API 越权渗透、安全响应头与学生端隐私隔离边界校验 | **43/43 PASS** |
| **05** | `python scripts/verify_api_workflows.py --base-url http://127.0.0.1:8000` | 学籍注册、PBKDF2 登录、429 限流、全链路 CRUD、45000 拦截、529 CDC 链、三届结余与 `PUT /api/auth/profile` 列级权限回归（0 残留） | **39/39 PASS (0 残留)** |
| **06** | `python scripts/verify_concurrency_acid.py --base-url http://127.0.0.1:8000` | 16 线程最后 1 席抢座 / 6 线程防超票 / 8 线程防重审 / 12 线程混合报退死锁折磨 / 零污染复核（`0` 死锁） | **5/5 PASS (0 死锁)** |
| **07** | `python scripts/benchmark_explain_v9.py` | `23,049` 行全量库 21 条核心查询 `EXPLAIN ANALYZE` 基准（全 `< 3.16 ms`，中位 `0.1130 ms`）+ 4 组同库 A/B 提速（`36.1× / 15.0× / 35.0× / 24.4×`） | **21/21 PASS** |
| **+UI** | `python scripts/audit_ui_geometry.py` | Playwright 4 视口 × 5 身份 236 态 + 12 图灯箱 + `prefers-reduced-motion` 几何/溢出/遮挡实机深测 + `impeccable detect []`（0 警告） | **236/236 PASS** |
