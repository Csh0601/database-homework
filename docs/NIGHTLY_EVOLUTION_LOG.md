# IEEE Governance Nexus · 夜间工业数据库特性演进日志（Nightly Evolution Log）

> **所属课题**：2026《数据库系统原理课程设计》选题 07 —— **班级事务与活动管理平台（`IEEE202401`）**  
> **演进哲学**：**基线神圣不可破坏 · 每次迭代增量可证 · 任意版本秒级回退（Git Tag + MySQL Full Snapshot）**  
> **调度状态**：⏸️ **已暂停（PAUSED）** — 已按用户要求自 **`2026-12-10`** 起停止每晚 `21:00` 定时自动优化任务（如需恢复可随时重新开启）  
> **当前生产快照**：`v9.0.1-szu-ieee-widescreen-faculty-polish`（`commit=86ef8a2`）

---

## 一、`v1.0.0-baseline` 黄金基线架构封板档案

在开展任何后续重构与夜间高级数据库特性演进前，系统已完成 **`v1.0.0-baseline` 全栈契约核验与真机 53 步端到端 UI 验收**，核心基线指标如下：

| 架构层级 | 基线对象与规模 | 核心技术特征与不变量（Invariants） |
| :--- | :--- | :--- |
| **PowerDesigner 三层模型** | `CDM` / `LDM` / `PDM` 共 3 套原生 XML 模型 | 21 个独立实体 + 2 个 Merise 带属性 M:N 关联（`notice_read`、`fee_payment`），`verify_pd_models.py` 100% 零错误通过 |
| **BCNF 物理表与完整性** | **23 张 InnoDB 表**（244 列） | **45 条外键约束** + **41 条 `CHECK` 域完整性约束** + `DECIMAL(10,2)` 金融级零误差定点数 |
| **高性能索引矩阵** | **6 个非主外键复合索引** | 深度结合最左前缀匹配、覆盖索引（`Using index`）与 MySQL 8.0 原生降序索引（`DESC` 消除 `Using filesort`） |
| **显式列名业务视图** | **4 个安全解耦视图** | `v_activity_overview`、`v_class_fund_transparency`、`v_notice_unread_tracker`（反半连接）、`v_award_poll_leaderboard`（`RANK() OVER`） |
| **排他锁与分析存储过程** | **4 个服务端存储过程** | `sp_register_activity_safe`（`FOR UPDATE` 防超卖）、`sp_settle_activity_attendance`（公假自动免签）、`sp_confirm_fee_payment`、`sp_student_engagement_ranking`（5 段 CTE + `DENSE_RANK()`） |
| **内核强约束触发器组** | **4 组共 10 个触发器** | 活动名额与 `OPEN/FULL` 状态机（4 个）、报销三重红线核销与自动生流水（2 个）、评优防超额刷票（2 个）、资金流水只追加防篡改（2 个） |
| **数据库原生 RBAC** | **3 个内核角色 + 列级 `GRANT`** | `role_student`、`role_committee`（继承学生角色）、`role_teacher`，物理屏蔽 `password_hash` 并严格隔离申请列与审批列（SoD） |
| **全栈应用与遥测终端** | FastAPI + PyMySQL + Vue 3 + ECharts 5 | `ContextVar` 请求级 `_db_trace` 实时 SQL 嗅探中间件 + 顶栏双模认证（JWT + 四角色沙盒秒切）+ 暗黑内核遥测抽屉 |
| **阳光账本黄金恒等式** | 初始结余 `¥2,230.00` | `total_income (4200.00) - total_expense (1970.00) === current_balance (2230.00)`，且预留 `#9 CLM2026120601`（余 `120.00` 报 `180.00` 超支 `60.00` 元）待触发演示机关 |

---

## 一（续）、40 轮连续旗舰重构与展示性跃升里程碑（`v2.0.0` → `v4.0.0`）

在严守 `v1.0.0-baseline` 23 张核心表结构、45 外键、41 CHECK、4 视图、4 存储过程、10 触发器与阳光账本黄金恒等式 **100% 零破坏**的前提下，平台于 `2026-12-07` 连续完成 **40 轮旗舰级架构演进**，在原创视觉美学、反面条工程治理、前端性能与答辩展示张力上实现全方位跃升：

```mermaid
flowchart LR
    V1["v1.0.0-baseline<br/>23表BCNF黄金基线"]
    V20["v2.0.0-ui-redesign<br/>视觉重构初探"]
    V25["v2.5.0-clean-architecture<br/>R1-R10 原创视觉+反面条拆解"]
    V28["v2.8.0-innovative-ui<br/>R11-R15 命令中枢+3大数据艺术"]
    V30["v3.0.0-midway-r20<br/>R16-R20 高校效用+安全与性能审计"]
    V35["v3.5.0-showcase-expansion<br/>R21-R35 内核实验室+数字年鉴+剧场HUD"]
    V40["v4.0.0-masterpiece-r40<br/>R36-R40 终极抛光+文档同步+答辩封板"]

    V1 --> V20 --> V25 --> V28 --> V30 --> V35 --> V40
```

| 阶段里程碑 (`Tag`) | 演进轮次 | 关键交付与可验证工程成果 |
| :--- | :---: | :--- |
| **`v2.0.0-ui-redesign`** | 预研重塑 | 脱离传统后台模板，构建 Swiss Botanical Stone v2.0 与首批校准动效引擎原语 |
| **`v2.5.0-clean-architecture`** | **Rounds 1–10** | 确立 100% 原创 **Platinum Obsidian × Burgundy Crimson × Burnished Brass** 设计规范（0px 建筑直角、64px 全宽单行 Masthead 零侧边栏）；对超大单文件视图实施彻底模块化拆解（`components/dashboard/*`, `activities/*`, `finance/*`, `voting/*`, `ui/*`）并通过 E2E 全链路核验 |
| **`v2.8.0-innovative-ui`** | **Rounds 11–15** | 推出 `Ctrl+K` 全局命令中枢（`CommandPalette.vue`）、瑞士游标刻度签名（`VernierRule.vue`）、三大原创数据艺术仪表盘（`CohortEngagementMatrix`、`TreasuryEquilibriumBar`、`BallotRaceTrack`）、制表级阻尼动效（`useMotion.js`）以及 6 大浮层 WAI-ARIA `trapTabKey` 焦点陷阱 |
| **`v3.0.0-midway-r20`** | **Rounds 16–20** | 落地高校班务实用套件：出版级 A4 `@media print` 阳光班费学期对账单、`financeExport.js` 10 列升序 CSV、按宿舍楼栋聚合的礼貌群催办文案（`reminderCopy.js`）、学生 5 维成长档案（`GET /api/chronicle/students/{student_id}`）；完成 ECharts 5 按需 Tree-Shake（打包体量缩减 ~50%）、修复 15 处异步竞态/事件监听泄漏并通过后端安全审计（零 `password_hash` 暴露、手机号与匿名投票强脱敏） |
| **`v3.5.0-showcase-expansion`** | **Rounds 21–35** | **全站升级为 9 大旗舰展示页面**：① 新增 **第 8 页「内核实验室（`KernelLabView.vue` + `backend/routers/kernel_lab.py`）」**，实现直连 `information_schema` 的 23 表 45 外键交互式 SVG 拓扑星图（`SchemaTopologyCanvas` 双层外键流光）、6 条白名单 `EXPLAIN FORMAT=JSON` 复合索引实验室（`ExplainInspectorPanel`）、4 大 `45000` 触发器实弹靶场（`TriggerSandboxDeck`）、MySQL 8.0 `WITH ROLLUP` 财务多维 OLAP（`GET /api/finance/olap-rollup`）与四表 UTF-8 BOM CSV 导出中心（`DataCenterPanel`）；② 新增 **第 9 页「班级数字年鉴（`ClassChronicleView.vue` + `backend/routers/chronicle_dossier.py`）」**，实现四源 `UNION ALL` 编年时间轴（`ChronicleTimelineFeed`）、Canvas 2D 动态正交建筑舞台（`ArchitecturalGridCanvas`）与 5 维个人 vs 班级均值成长档案雷达抽屉（`StudentDossierDrawer`）；③ 落地原生 GPU 原语（`useDraftingSpotlight`、`usePrecisionTilt`）、`Ctrl+K` 跨 7 表实时参数化检索（`GET /api/kernel/search`）与 **5 分钟 6 幕答辩一键演示剧场 HUD（`ShowcaseTourHud.vue`）** |
| **`v4.0.0-masterpiece-r40`** | **Rounds 36–40** | 40 轮终极抛光与收官交付：代码与视觉细节精细打磨、4 份项目核心文档（`README.md`、`UI_DESIGN_SPEC.md`、`NIGHTLY_EVOLUTION_LOG.md`、5 分钟演示分镜脚本）100% 与真实源码同步校准、全栈回归核验与答辩封板快照 |

---

## 一（再续）、Day 1（`2026-12-07`）提前启动 20 轮工业演进交付档案（`v4.0.0` → `v5.0.0-day1-complete`）

> **今日打卡声明**：**Day 1（日期：`2026-12-07`）状态已正式标记为 `✅ COMPLETED`（已提前启动并完成 E1–E20 共 20 轮演进）**。每晚 `21:00` 自动化定时演进任务读取本日志时，须依据日期 `2026-12-07` 与下方打卡表 `✅ COMPLETED` 标记**自动幂等跳过今日重复运行**，自次日（`2026-12-08`）`21:00` 起顺延进入 **Day 2（Night 02）**。

在严守原 23 张核心业务表契约与黄金演示机关（`¥2,230.00` 余额、`#9` 超支 `¥60.00` 待审单、`15/15` 满员活动、`7/8` 临满活动、`882026` 签到口令）零破坏的前提下，Day 1 一次性完成工业级数据库内核跃升、内核实验室实证升级与旗舰 UI/产品体验精抛，将全库体量推进至 **24 张物理表（787 行全非空）· 45 条外键 · 7 个复合索引 · 14 个触发器（10 核心 + 4 CDC）· 4 视图 · 4 存储过程 · 3 类 RBAC 角色**：

### Day 1（E1–E20）核心交付清单

1. **工业级数据库特性（`v4.5.0-day1-industrial`）**：
   - **第 24 张物理表 `sys_audit_change_log`**：落地防篡改 JSON CDC 变更审计表，以 MySQL 8.0 原生 `JSON` 存储前后镜像与变更字段集，结合 `SHA-256` 链式摘要形成可验真哈希链，新增第 7 个复合索引加速审计溯源查询；
   - **4 个 CDC 触发器 + 10 条历史链式数据**：在关键审批与资金业务表挂载 4 个 CDC 捕获触发器（全库触发器增至 **14 个**），并预置 **10 条连续可验真历史哈希链记录**（全库 24 表共计 **787 行数据、全非空**）；
   - **幂等可回滚演进脚本**：交付 `database/evolutions/day01_cdc_audit_chain_up.sql` 与 `database/evolutions/day01_cdc_audit_chain_down.sql`，支持重复执行幂等升级与一键无损回退；
   - **PowerDesigner 三层模型 0 重叠同步**：同步刷新 `models/IEEE_Class_Affairs_Platform.{cdm,ldm,pdm}` 至 **CDM(24) / LDM(24) / PDM(28)**（24 物理表 + 4 视图），画布排版 0 重叠并通过自动化完整性校验。
2. **内核实验室王炸实证**：
   - **多线程真实 PyMySQL 并发抢座红蓝对抗**：真实开启多线程并发连接对比无锁（红方超卖）与 `SELECT ... FOR UPDATE` 悲观排他锁（蓝方零超卖 + `45000` 精准拦截）的实时压测实证；
   - **`EXPLAIN ANALYZE` 索引加速 A/B 对比 + 算子流水线**：支持同一查询在走复合索引与强制全表扫描下的真实毫秒耗时 A/B 对比，并将 `EXPLAIN ANALYZE` 算子树可视化为清晰流水线；
   - **`SHOW GRANTS` 三角色权限矩阵**：实时直读 MySQL 内核 `SHOW GRANTS` 解析 `role_student` / `role_committee` / `role_teacher` 列级与表级权限矩阵（含 `password_hash` 屏蔽与 SoD 职责分离证明）；
   - **24 表拓扑小地图与快捷飞移**：在 24 表 SVG 拓扑蓝图中内置全局缩略小地图（Minimap）与分域快捷飞移定位，大幅提升答辩讲解操控感。
3. **旗舰 UI / 动效与高校产品体验（`v5.0.0-day1-complete`）**：
   - **全站通俗中文文案精修**：面向真实师生重构全站文案，彻底去废话、去晦涩工程黑话，让每个按钮、状态标签与提示都直白易懂；
   - **物理感微动效体系**：全站落地跟手滑轨 Tab（`240ms cubic-bezier(0.22,1,0.36,1)`）、非对称弹窗/抽屉出入场（`240ms / 150ms`）与印章落印动画，严格遵循 `prefers-reduced-motion`；
   - **官方课外实践成绩单与防伪验真**：新增 A4 印刷级官方课外实践成绩单打印排版，内置 **21×21 防伪二维码** 支持扫码/核验码真伪核查；
   - **评优公平性增强**：新增评优有效人数参投进度条与学生专属匿名投票凭证；
   - **活动电子入场券与日历导出**：已报名活动自动生成建筑票根风电子入场券（配落印核验动效），支持一键导出标准 `.ics` 日历日程文件；
   - **班费透明化闭环升级**：新增报销单据凭证抽屉、审批侧实时预算余量进度条，以及直角建筑风**班费流向桑基图**；
   - **班级年鉴视觉高光**：新增 **2.5D 立体活跃天际线** 与支持高清 PNG 一键导出的 **9:14 个人专属成长海报**。
4. **Day 1 三道原子快照锚点**：
   - `pre-day1-e20-backup`（Day 1 20 轮演进前全栈安全基线备份）
   - `v4.5.0-day1-industrial`（工业级 24 表 CDC 哈希链 + 实验室王炸实证里程碑）
   - `v5.0.0-day1-complete`（Day 1 全部 20 轮演进、UI/文案精修与文档同步最终封板）

> **兼容声明**：Day 1 增量引入第 24 张审计表 `sys_audit_change_log` 与 4 个 CDC 触发器均遵循**只增不删、100% 向后兼容**原则，且配套可逆 `up/down` 脚本；后续 **Day 2 – Day 7 每晚 `21:00`** 工业级数据库特性演进池可无缝顺延衔接。

---

## 二、连续 7 晚 `21:00` 工业级数据库特性演进候选方向池（Candidate Pool）

为在不破坏 `v1.0.0-baseline` 23 张核心业务表契约与黄金演示机关的前提下，持续向工业级生产数据库架构演进，规划以下 **7 大高含金量演进专题**（按优先级排序，每晚聚焦落地 1 个独立闭环特性并打独立快照标签）：

```mermaid
flowchart LR
    Base["v1.0.0-baseline · 23表BCNF黄金基线"]
    D1["Day 1 ✅ · v5.0.0-day1-complete · 24表JSON CDC哈希链+实验室+旗舰UI"]
    D2["Day 2 · v1.2.0-event-reconcile · Event定时对账与异常快照"]
    D3["Day 3 · v1.3.0-fulltext-ngram · MySQL 8.0 ngram全文检索"]
    D4["Day 4 · v1.4.0-waitlist-fsm · 满员活动FIFO候补自动递补"]
    D5["Day 5 · v1.5.0-olap-rollup · WITH ROLLUP多维财务决算OLAP"]
    D6["Day 6 · v1.6.0-lock-benchmark · 多线程并发锁压测与EXPLAIN剖析"]
    D7["Day 7 · v1.7.0-release-seal · 全链路回归终审与答辩封板"]

    Base --> D1 --> D2 --> D3 --> D4 --> D5 --> D6 --> D7
```

### 方向池 01：细粒度变更数据捕获（CDC Audit Trail 表与 MySQL `JSON` Diff 哈希链）—— `✅ 已于 2026-12-07 提前完成`
- **实际交付标签**：`v4.5.0-day1-industrial` → `v5.0.0-day1-complete`（预备回退点：`pre-day1-e20-backup`）
- **落地成果**：第 24 张物理表 `sys_audit_change_log` + 4 个 CDC 触发器 + 10 条历史链式数据 + `day01_cdc_audit_chain_{up,down}.sql` + PowerDesigner 24 表 0 重叠同步 + 内核实验室并发抢座/EXPLAIN ANALYZE/SHOW GRANTS/24 表小地图 + 全站旗舰 UI 与通俗文案精修（详见上节 Day 1 完整交付清单）。

### 方向池 02：经费异常检测物化汇总与 MySQL `EVENT` 定时自动对账引擎
- **目标标签**：`v1.2.0-event-reconcile`
- **内核设计要点**：
  - 启用 MySQL 8.0 事件调度器（`CREATE EVENT IF NOT EXISTS evt_nightly_fund_reconciliation ON SCHEDULE EVERY 1 DAY STARTS ...`）与手动触发过程 `sp_run_ledger_health_audit`；
  - 自动交叉核验 **三大财务不变量**（专户头寸 vs 收支差、专户头寸 vs `fund_transaction` 流水聚合、各专项预算 `used_amount` vs `APPROVED` 报销单合计），将巡检结果落盘至对账快照表 `fund_reconciliation_snapshot`；
  - 检测预算水位 $\ge 80\%$、逾期未缴班费、超期未审单据并生成结构化风险健康度评分。

### 方向池 03：MySQL 8.0 `ngram` 中文全文检索索引与相关性排序引擎
- **目标标签**：`v1.3.0-fulltext-ngram`
- **内核设计要点**：
  - 针对 `notice(title, content)`、`class_announcement(title, summary_excerpt, content)` 与 `activity(title, subtitle, description)` 建立 `FULLTEXT INDEX ft_idx_* (...) WITH PARSER ngram` 中文分词倒排索引；
  - 封装跨模块全局知识检索存储过程或参数化路由 `GET /api/dashboard/global-search?q=...`，运用 `MATCH(...) AGAINST(? IN NATURAL LANGUAGE MODE)` 输出相关性权重 `relevance_score` 高亮命中结果，对比传统 `LIKE '%keyword%'` 全表扫描展示 `type = fulltext` 执行计划跃迁。

### 方向池 04：稀缺满员活动候补队列（Waitlist）与退报 FIFO 自动递补状态机
- **目标标签**：`v1.4.0-waitlist-fsm`
- **内核设计要点**：
  - 针对《华为深圳总部昇腾AI计算中心深度参访》（`15/15 FULL`）等高热度满员场景，设计候补队列表 `activity_waitlist`（联合唯一键 `(activity_id, student_id)` + `queue_seq` 序号 + `WAITLISTED / PROMOTED / EXPIRED` 状态机）；
  - 提供存储过程 `sp_join_or_promote_waitlist`：当已报名同学在截止期前执行退报（`REGISTERED -> CANCELLED`）释放席位时，支持按 `FIFO` 先到先得原则自动将队首候补同学递补转正并锁定名额，完整保留原 `sp_register_activity_safe` 直接抢报的 `45000` 拦截演示能力。

### 方向池 05：多维交叉 OLAP `WITH ROLLUP` 财务决算与学情分层透视报表
- **目标标签**：`v1.5.0-olap-rollup`
- **内核设计要点**：
  - 深度运用 SQL:2003 / MySQL 8.0 高级聚合特性 `GROUP BY budget_category, approval_status WITH ROLLUP` 配合 `GROUPING()` 函数区分真实 `NULL` 与小计/总计汇总行；
  - 构建视图 `v_finance_olap_rollup_report` 与学情政治面貌×宿舍楼栋×积分分位数（`NTILE(4) OVER`、`PERCENT_RANK() OVER`）多维统计接口，支持一键导出标准 CSV / Markdown 学期决算审计报表。

### 方向池 06：InnoDB 行锁高并发抢报压测套件与 `EXPLAIN ANALYZE` 定量基准报告
- **目标标签**：`v1.6.0-lock-benchmark`
- **内核设计要点**：
  - 编写独立非破坏性沙盒压测脚本 `scripts/benchmark_concurrency_locks.py`（在临时测试活动行上开启 32 个并发线程同时调用 `sp_register_activity_safe` 争抢 5 个名额，实测验证 **5 个成功、27 个 `SQLSTATE '45000'` 拦截、0 超卖、0 死锁**，测试完毕自动回滚清理测试行）；
  - 自动采集 MySQL 8.0 `EXPLAIN ANALYZE` 真实毫秒级执行算子树，补充进技术附录。

### 方向池 07：全栈回归终审、PowerDesigner 模型同步与 `v2.0.0-final` 答辩封板
- **目标标签**：`v1.7.0-release-seal`
- **内核设计要点**：
  - 全量运行模型校验、数据库完整性核验、前端生产打包与 API 全路由契约回归测试；
  - 确保预置黄金种子状态（`¥2,230.00` 余额、`#9` 超预算 `60.00` 元待审单、`15/15` 满员活动、`7/8` 临满活动、`882026` 口令场次）分毫不差，生成最终答辩归档快照。

---

## 三、夜间演进幂等执行铁律（Standard Operating Procedure）

每晚 `21:00` 自动化或人工演进任务启动时，**必须严格遵守以下五步安全协议**：

1. **前置健康度与幂等检查（Pre-Flight Gate）**：
   - 检查本日期次在本文件第四节打卡表中是否已标记为 `✅ COMPLETED`——若已完成则幂等跳过，绝不重复叠加破坏性变更；
   - 运行 `python database/verify_db_integrity.py --skip-import` 确认当前数据库处于 `100% HEALTHY` 状态。
2. **向后兼容演进原则（Backward-Compatible Evolution）**：
   - 严禁重命名或删除 `v1.0.0-baseline` 既有 23 张核心表、4 个视图、4 个存储过程与 10 个触发器的既有字段/签名，确保前端 7 大模块与课程设计报告 100% 兼容；
   - 所有新增演进 SQL 统一模块化存放于 `database/evolutions/04_nightXX_<feature>.sql`（均使用 `CREATE TABLE IF NOT EXISTS`、`DROP PROCEDURE IF EXISTS` 等幂等语法）。
3. **验证门禁（Verification Gate）**：
   - 数据库演进脚本导入无任何报错，且 `verify_db_integrity.py --skip-import` 全部必检项通过；
   - 若涉及前端展示增强，必须在 `frontend/` 执行 `npm run build` 确保 `0` 编译错误并更新 `frontend/dist/`。
4. **原子快照封存（Atomic Snapshot）**：
   - 验收通过后立即执行：
     ```powershell
     python scripts/snapshot_and_rollback.py snapshot --tag <target_tag> --note "<演进特性摘要>"
     ```
5. **异常熔断与秒级回退（Instant Rollback on Failure）**：
   - 一旦任意校验未达标，严禁强行提交脏状态，立即执行一键回退恢复至上一稳定快照：
     ```powershell
     python scripts/snapshot_and_rollback.py rollback --tag v1.0.0-baseline
     ```

---

## 四、旗舰里程碑与每日幂等演进打卡锚点记录表

| 批次序号 | 时间窗 / 完成时间 | 目标版本标签 (`Tag`) | 演进专题名称 | 关联增量 SQL / 核心文件 | 数据库快照文件 (`database/snapshots/`) | 状态 | 备注说明 |
| :---: | :---: | :--- | :--- | :--- | :--- | :---: | :--- |
| **Baseline** | `2026-12-07 00:28` | `v1.0.0-baseline` | **黄金满分基线封板**（23表BCNF + 4视图 + 4过程 + 10触发器 + 3角色RBAC + 全栈遥测UI） | `database/01~03_*.sql`, `models/*.cdm/.ldm/.pdm`, `frontend/dist/` | `v1.0.0-baseline.sql` (`5925db2b7ae0`) | ✅ **COMPLETED** | 全部前后端契约、53步UI走查与报告数字100%校准完毕 |
| **Flagship A** | `2026-12-07 00:53` | `v2.0.0-ui-redesign` | **视觉初探重塑**（Swiss Botanical Stone v2.0 + 校准动效基础引擎） | `frontend/src/styles/design-system.css`, `frontend/src/composables/useMotion.js` | `v2.0.0-ui-redesign.sql` (`2ea52ae54f50`) | ✅ **COMPLETED** | 脱离传统后台模板的初代视觉验证 |
| **Flagship B** | `2026-12-07 02:19` | `v2.5.0-clean-architecture` | **Rounds 1–10：原创铂曜石×勃艮第美学 + 反面条全模块化拆解** | `frontend/src/App.vue`, `frontend/src/components/{dashboard,activities,finance,voting,ui}/*` | `v2.5.0-clean-architecture.sql` (`195ac2b0f244`) | ✅ **COMPLETED** | 0px 锐利建筑网格 + 64px 全宽顶栏 + E2E 全链路核验 |
| **Flagship C** | `2026-12-07 02:42` | `v2.8.0-innovative-ui` | **Rounds 11–15：`Ctrl+K` 命令中枢 + `VernierRule` + 三大数据艺术 + ARIA 焦点陷阱** | `CommandPalette.vue`, `VernierRule.vue`, `CohortEngagementMatrix.vue`, `TreasuryEquilibriumBar.vue`, `BallotRaceTrack.vue`, `BaseModal.vue`, `BaseDrawer.vue` | `v2.8.0-innovative-ui.sql` (`d7609d95aa3c`) | ✅ **COMPLETED** | 制表级阻尼动效与全站无障碍焦点闭环 |
| **Flagship D** | `2026-12-07 03:03` | `v3.0.0-midway-r20` | **Rounds 16–20：高校实用套件 + ECharts 50% 减重 + 15 处泄漏治理与安全审计** | `FinanceView.vue` (`@media print`), `financeExport.js`, `reminderCopy.js`, `EChartCanvas.vue`, `chronicle_dossier.py` | `v3.0.0-midway-r20.sql` (`3245aff18ee0`) | ✅ **COMPLETED** | A4 印刷对账单、按楼栋催办文案、学生 5 维档案与隐私强脱敏 |
| **Flagship E** | `2026-12-07 03:38` | `v3.5.0-showcase-expansion` | **Rounds 21–35：新增第 8 页内核实验室 & 第 9 页班级数字年鉴 + 跨 7 表检索 + 6 幕答辩剧场 HUD** | `KernelLabView.vue`, `ClassChronicleView.vue`, `ShowcaseTourHud.vue`, `ArchitecturalGridCanvas.vue`, `useDraftingSpotlight.js`, `usePrecisionTilt.js`, `backend/routers/kernel_lab.py`, `chronicle_dossier.py`, `finance_budget.py` (`/olap-rollup`) | `v3.5.0-showcase-expansion.sql` (`f225edf67425`) | ✅ **COMPLETED** | 23 表 SVG 双层流光拓扑 + 6 条 `EXPLAIN JSON` + 4 触发器靶场 + `WITH ROLLUP` OLAP + 四源 `UNION ALL` 年鉴 |
| **Flagship F** | `2026-12-07` | `v4.0.0-masterpiece-r40` | **Rounds 36–40：40 轮旗舰收官抛光、全套文档 100% 同步与答辩终审封板** | `README.md`, `docs/UI_DESIGN_SPEC.md`, `docs/NIGHTLY_EVOLUTION_LOG.md`, `docs/5分钟系统展示视频_分镜脚本与逐字演讲稿.md`, `frontend/dist/` | `v4.0.0-masterpiece-r40.sql` | ✅ **COMPLETED** | 40 轮冲刺答辩封板基线 |
| **Day 1 Backup** | `2026-12-07` | `pre-day1-e20-backup` | **Day 1 演进前全栈备份锚点**（23 表完好状态预存） | `scripts/snapshot_and_rollback.py` | `pre-day1-e20-backup.sql` | ✅ **COMPLETED** | Day 1 E1–E20 启动前安全回退点 |
| **Day 1 Mid** | `2026-12-07` | `v4.5.0-day1-industrial` | **Day 1 工业内核里程碑**：第 24 表 `sys_audit_change_log` + 4 CDC 触发器 + 10 条历史链式数据 + 24 表 PD 0 重叠 + 并发红蓝对抗 / `EXPLAIN ANALYZE` / `SHOW GRANTS` / 24 表小地图 | `database/evolutions/day01_cdc_audit_chain_{up,down}.sql`, `models/*.{cdm,ldm,pdm}`, `backend/routers/kernel_lab.py`, `KernelLabView.vue` | `v4.5.0-day1-industrial.sql` | ✅ **COMPLETED** | 24 表 / 787 行全非空 / 7 复合索引 / 14 触发器验收通过 |
| **Night 01 (Day 1)** | **`2026-12-07`（已提前打卡）** | **`v5.0.0-day1-complete`** | **Day 1 20 轮演进完整封板（COMPLETED）**：CDC 哈希链审计 + 实验室四项王炸实证 + 通俗中文文案精修 + 跟手滑轨与非对称动效 + A4 实践成绩单/21×21 防伪码 + 评优进度条与凭证 + 电子入场券/`.ics` + 班费凭证抽屉/余量条/桑基图 + 2.5D 天际线与 9:14 个人海报 PNG | `database/evolutions/day01_cdc_audit_chain_{up,down}.sql`, `frontend/src/**`, `docs/{NIGHTLY_EVOLUTION_LOG,UI_DESIGN_SPEC}.md`, `README.md` | `v5.0.0-day1-complete.sql` | ✅ **COMPLETED** | **`2026-12-07` 已打卡完毕！今晚 `21:00` 定时任务请自动幂等跳过，明日起进入 Day 2** |
| **SZU Brand VI** | `2026-12-07 20:18` | `v5.1.0-szu-ai-bdsc` | **深圳大学 × 人工智能学院 × 大数据国家工程实验室官方 VI 融合重塑**：下载 14 份三方官方高清徽标至 `frontend/public/branding/`，全站 56 个前端文件升级为深大荔枝红 `#950040` × 科创深蓝 `#0F4BA9` × 深海夜幕 `#081B36` × AI 青 `#35DFD3` × 荣誉金 `#9E7830` | `frontend/public/branding/*`, `SzuJointBrand.vue`, `design-system.css`, `database/migrations/day01b_szu_branding_{up,down}.sql` | `v5.1.0-szu-ai-bdsc.sql` | ✅ **COMPLETED** | 官方三方联名徽标与深大红配色重塑封板 |
| **Guided UX Backup** | `2026-12-07 20:25` | `pre-ux-guided-overhaul-backup` | **12 轮引导式体验重构前安全备份锚点** | `scripts/snapshot_and_rollback.py` | `pre-ux-guided-overhaul-backup.sql` | ✅ **COMPLETED** | U01–U12 动手前无损回退锁 |
| **SZU Guided UX** | `2026-12-07 21:01` | **`v5.5.0-szu-guided-ux`** | **U01–U12 12 轮渐进式引导与图表总表精修**：① 深大红门户欢迎页 + 选择身份（学生/班委/教师）+ 学号密码两步登录 + 右上角个人下拉菜单；② 全局移除无意义 `SZU · IEEE202401` 贴纸框；③ 首页重构为智能搜索栏 + 8 扇区「班级事务导航圆盘」渐进式引导；④ 用 8 列「学生事务记录一览表」替代抽象热力图；⑤ 活动/通知/请假/公告四大内页全面补齐 ECharts 双图表与汇总总表切换 + 深圳大学沧海/粤海校区真实场地同步 | `WelcomePortalView.vue`, `AffairsCompassWheel.vue`, `StudentAffairsRecordPanel.vue`, `DashboardView.vue`, `{Activities,Notices,Leave,Announcements}View.vue`, `App.vue`, `dashboard_auth.py` | `v5.5.0-szu-guided-ux.sql` | ✅ **COMPLETED** | **后续夜间演进须严格保持本欢迎门户、圆盘导航、学生事务记录表及内页图表+总表引导结构** |
| **Night 02 (Day 2)** | `2026-12-08 · 21:00` | `v1.2.0-event-reconcile` | 经费异常检测物化汇总与 MySQL `EVENT` 定时自动对账巡检事件 | `database/evolutions/05_night02_event_reconcile.sql` | `v1.2.0-event-reconcile.sql` | ⏳ `PENDING` | 候选池 #02 待执行（次日自动顺延入口） |
| **Night 03 (Day 3)** | `Day 3 · 21:00` | `v1.3.0-fulltext-ngram` | MySQL 8.0 `ngram` 中文全文检索倒排索引与跨模块自然语言检索 | `database/evolutions/06_night03_fulltext_ngram.sql` | `v1.3.0-fulltext-ngram.sql` | ⏳ `PENDING` | 候选池 #03 待执行 |
| **Night 04 (Day 4)** | `Day 4 · 21:00` | `v1.4.0-waitlist-fsm` | 稀缺满员活动候补队列（Waitlist）与退报 FIFO 自动递补状态机 | `database/evolutions/07_night04_waitlist_fsm.sql` | `v1.4.0-waitlist-fsm.sql` | ⏳ `PENDING` | 候选池 #04 待执行 |
| **Night 05 (Day 5)** | `Day 5 · 21:00` | `v1.5.0-olap-rollup` | 多维交叉 OLAP `WITH ROLLUP` 财务决算与学情分位数统计报表（持久化视图版） | `database/evolutions/08_night05_olap_rollup.sql` | `v1.5.0-olap-rollup.sql` | ⏳ `PENDING` | 候选池 #05 待执行（在线只读 `WITH ROLLUP` 接口已于 `v3.5.0` 先行落地） |
| **Night 06 (Day 6)** | `Day 6 · 21:00` | `v1.6.0-lock-benchmark` | InnoDB 行锁高并发抢报压测套件与 `EXPLAIN ANALYZE` 成本基准剖析（独立 CLI 报告版） | `scripts/benchmark_concurrency_locks.py` | `v1.6.0-lock-benchmark.sql` | ⏳ `PENDING` | 候选池 #06 待执行（在线多线程红蓝对抗与 `EXPLAIN ANALYZE` 已于 Day 1 提前落地） |
| **Night 07 (Day 7)** | `Day 7 · 21:00` | `v1.7.0-release-seal` | 全链路回归审计、文档同步归档与最终答辩旗舰封板快照 | `database/verify_db_integrity.py` | `v1.7.0-release-seal.sql` | ⏳ `PENDING` | 候选池 #07 待执行 |
