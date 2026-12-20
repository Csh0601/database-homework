# `v10.0.0` 20 轮全栈精修、数据扩容与代码净化总报告（`v9.0.0 → v10.0.0`）

> **项目名称**：深圳大学 · 人工智能（IEEE 荣誉班）班级事务与活动管理平台  
> **联合培养依托**：深圳大学人工智能学院 × 大数据系统计算技术国家工程实验室（BDSC）  
> **覆盖建制**：2024 级（60 人）、2025 级（62 人）、2026 级（49 人）共 171 名真实在籍本科生、1 位专职辅导员（`T2024001` 陆承安）、57 位真实学业导师及 18 名模拟班委  
> **版本跃迁**：`v9.0.0 Production Release` → **`v10.0.0 Production Release`**（20 轮定向精修封板）  
> **基线底座**：MySQL `8.0.40` InnoDB（24 表 · **11,210 行** · 257 列） · FastAPI + 原生参数化 PyMySQL · Vue 3.5 + Vite 6 · SAP PowerDesigner 16.7

---

## 一、`v9.0.0 → v10.0.0` 核心量化指标对比

| 评估维度 | `v9.0.0` 基线 | `v10.0.0` 实测结果 | 变化幅度与工程收益 |
| :--- | :--- | :--- | :--- |
| **数据库全库规模** | 24 表 · 257 列 · `4,014` 行 | 24 表 · 257 列 · **`11,210` 行** | 净扩容 **`+7,196` 行（`+179%`）**，跨 17 个月多学期仿真数据 |
| **防篡改 CDC 审计链** | `83` 条 SHA-256 链（0 断点） | **`245` 条 SHA-256 链（0 断点）** | 覆盖 21 预算 / 69 报销 / 89 请假 / 66 评优状态跃迁，双引擎验真 100% 闭合 |
| **三届专户实时结余** | `2,230.00 / 4,740.00 / 3,860.00` | **`3,460.00 / 4,900.00 / 2,800.00`** | 383 笔流水逐笔递推差额 `0.00`，三账恒等式精确守恒 |
| **DDL 与内核 SQL 精简** | `01` + `02` 含 `231` 行冗余注释 | 净精简 **`356` 行**，注释压至 **`26` 行（`-88.7%`）** | 仅保留关键约束、索引选型与并发锁序注释，脚本紧凑清晰 |
| **视图内核执行计划** | `v_mentor_mentee_overview` 全表聚合派生表（单导师点查 `8.72 ms` / `8,261` 行） | 改写为 **`LEFT JOIN LATERAL (...) ON TRUE`** + **`WINDOW w_poll`** | 单导师点查 **Q13 `8.72 ms → 0.172 ms`（`50.7×` 提速）**，扫描行 **`8,261 → 151`（`-98.2%`）**；评优榜单消除双次窗口物化并保持条件推入 |
| **后端 Python 代码量** | `15,397` 行（注释 `321` 行） | **`13,068` 行**（注释 `100` 行） | 净减 **`2,329` 行（`-15.1%`）**；6 大路由消除 `SELECT *` 与 `N+1` 子查询；沉淀 `backend/utils.py` 10 个公共工具 |
| **前端 `frontend/src` 代码量** | `67,380` 行（65 个 `.vue` 含大量冗余注释） | **`55,777` 行**（全前端仅留 `35` 行高信噪比注释） | 净减 **`11,603` 行（`-17.2%`）**；65 个 `.vue` 冗余注释清零；样式收敛至 `design-system.css` 与 `workbench-shared.css`；沉淀 `utils/format.js` 20 个工具 |
| **静态质量与安全门禁** | 部分冗余样式与零星未收敛工具 | `impeccable detect` **`[]`（0 警告）**；`vite build` 零错零警；红线词全零 | 6/6 处 `v-html` 全部过 XSS 清洗；无 `transition: all` / `Inter` / `console.log` / 禁用高亮色 |
| **六大自动化验收套件** | 基线通过 | **6/6 套件 100% PASS** | 16 线程 ACID `5/5 (489.7 ms, 0 死锁)` · RBAC `43/43` · API `33/33 (0 残留)` · EXPLAIN `21/21` · DB 13 项沙盒 · PD 模型 0 重叠 |

---

## 二、五大专项工程落盘明细

### 专项一：确定性多学期数据扩容（`scripts/generate_v10_seed.py`）

为验证万级业务记录下的索引选择度、多学期现金流图表及复杂聚合视图性能，v10.0.0 新增确定性种子构建脚本 `scripts/generate_v10_seed.py`（固定随机种子 `20261219`），在不破坏一手真实建制底座与全部锚点测试用例的前提下，将全库由 `4,014` 行扩展至 **`11,210` 行（`+179%`）**：

1. **真实底座与隐私红线 100% 不变**：
   - 保留 `2024 / 2025 / 2026` 三届行政班级（`class_info` 3 行）、`171` 名真实学号与姓名在籍本科生（含 `6` 条原始导师异动备注）、`58` 名真实教职工（专职辅导员 `陆承安` `T2024001` + `57` 位学业导师）及 `18` 名模拟班委分工。
   - 坚持 **100% 零敏感学业成绩与分数排名** 隐私原则，全库仅记录非敏感实绩项数 `milestone_count`、第二课堂积分与日常班务参与记录，全量文本及 JSON 字段均经违禁词自动化扫描零检出。
2. **24 张 BCNF 基表精确行分布（合计 `11,210` 行，全非空、46 外键 0 孤儿）**：
   - **组织与师资域（250 行）**：`class_info` (3)、`student` (171)、`teacher` (58)、`committee_member` (18)。
   - **活动与考勤域（4,769 行）**：`activity_category` (5)、`activity` (72：27 `OPEN` / 3 `FULL` / 42 `ENDED`)、`activity_registration` (2,611：2,604 `REGISTERED` / 7 `CANCELLED`)、`checkin_session` (48：42 `SETTLED` / 6 `ACTIVE`)、`checkin_record` (1,991：1,738 `PRESENT` / 147 `LATE` / 37 `LEAVE` / 69 `ABSENT`)、`activity_summary` (42)。
   - **阳光班费财务域（831 行）**：`class_fund_account` (3)、`fund_budget` (24：21 `APPROVED` / 3 `PENDING`)、`fee_collection_batch` (6：3 `COLLECTING` + 3 `CLOSED`)、`fee_payment` (334：320 `PAID` / 14 `UNPAID`)、`expense_claim` (81：60 `APPROVED` / 9 `REJECTED` / 12 `PENDING`)、`fund_transaction` (383 笔跨 17 个月流水：3 `OPENING` + 320 `FEE_PAYMENT` + 60 `EXPENSE_CLAIM`，三专户分别 129 / 140 / 114 笔)。
   - **日常治理与民主评议域（5,115 行）**：`notice` (60：21 `URGENT` / 21 `IMPORTANT` / 18 `NORMAL`，45 条必读确认)、`notice_read` (3,130，未读追踪 154 条)、`leave_request` (96：含活动时间冲突检测样本，27 `PENDING` / 34 `APPROVED` / 20 `REPORTED_BACK` / 15 `REJECTED`)、`award_poll` (12：6 `ENDED` / 6 `VOTING`，12 场参与率 `81.7%–98.0%` 全超 `66.7%` 法定线)、`award_candidate` (72：66 `QUALIFIED` / 6 `PENDING`)、`award_vote` (1,700)、`class_announcement` (45)。
   - **防篡改 CDC 审计域（245 行）**：`sys_audit_change_log` (245：`fund_budget` 21 / `expense_claim` 69 / `leave_request` 89 / `award_candidate` 66，创世 `#1` `7c9afb8bd1ac9939...` 至链尾 `#245` `03e1e323d86357c2...`，0 断点)。
3. **三届班费实时结余精确守恒**：
   - **2024 级专户（`account_id = 1`）**：累计收入 `10,700.00` − 累计支出 `7,240.00` = **`3,460.00` 元**；
   - **2025 级专户（`account_id = 2`）**：累计收入 `11,460.00` − 累计支出 `6,560.00` = **`4,900.00` 元**；
   - **2026 级专户（`account_id = 3`）**：累计收入 `7,450.00` − 累计支出 `4,650.00` = **`2,800.00` 元**。

---

### 专项二：MySQL 8.0 SQL 脚本净化与视图执行计划深度优化

1. **DDL 与内核编程脚本瘦身**：
   - 对 `database/01_schema_tables.sql` 与 `database/02_views_triggers_procs.sql` 执行结构化精简，净削减 **`356` 行**，注释行数由 `231` 压缩至 `26`（`-88.7%`），保留全部 24 表、46 外键、41 CHECK、12 复合索引、5 视图（120 列）、15 触发器、5 存储过程、3 存储函数、1 定时事件与 3 类 RBAC 角色定义。
2. **`v_mentor_mentee_overview` 引入 `LEFT JOIN LATERAL (...) ON TRUE` 改写**：
   - 在万级数据规模下，原视图通过全表 `GROUP BY` 派生表聚合报名、考勤、请假与未读通知，导致单导师点查（如 `WHERE mentor_teacher_id = 8`）被迫先物化全库 171 名学生的聚合结果，扫描行膨胀至 `8,261` 行，延迟升至 `8.72 ms`。
   - 改写为 MySQL 8.0 原生相关派生表 **`LEFT JOIN LATERAL (...) ON TRUE`** 后，优化器先经覆盖索引 `idx_student_mentor_status_class_pts` 精准命中目标导师名下 5 名学生，再针对这 5 个 `student_id` 走索引探测关联子表，**单导师点查 Q13 耗时从 `8.72 ms` 降至 `0.172 ms`（`50.7×` 提速），扫描行数从 `8,261` 降至 `151`（`-98.2%`）**。
3. **`v_award_poll_leaderboard` 命名窗口 `WINDOW w_poll` 改写**：
   - 将 `vote_rank` 与 `is_within_quota` 共用的窗口定义提取为命名窗口 **`WINDOW w_poll AS (PARTITION BY ac.poll_id ORDER BY ac.vote_count DESC, s.activity_points DESC, ac.milestone_count DESC)`**，消除重复窗口物化临时表开销，同时严格维持 `ac.poll_id` 投影与 `PARTITION BY` 一致性，使 `Q04` 持续触发 **Derived Condition Pushdown**（`ALL(ac) → ref(ac)`，命中 `uk_poll_stu`，扫描行 `38 → 14`）。
4. **万级数据规模下 21 条查询 `EXPLAIN ANALYZE` 实测摘要（见 [DB_QUERY_PERFORMANCE_REPORT.md](./DB_QUERY_PERFORMANCE_REPORT.md)）**：
   - 在 `11,210` 行实时数据集上，全部 21 条查询通过回归基准且耗时稳定收敛在 **`0.0001 ms ~ 2.5600 ms`**：
     - `Q04`（评优榜单）：`ALL(ac) → ref(ac)`，命中 `uk_poll_stu`，扫描行 `38 → 14`（`0.3930 ms`）；
     - `Q06`（批次未缴名单）：命中 `idx_fee_payment_batch_status`，扫描行 `32 → 5`（`0.0184 ms`）；
     - `Q07`（待审报销队列）：命中 `idx_expense_claim_status_created`，消除 `Using filesort`（`YES → NO`，`0.0459 ms`）；
     - `Q07b`（单预算待审单）：`0.0219 ms → 0.0152 ms`（`-30.6%`）；
     - `Q09b`（导师名下学子排序）：命中覆盖索引 `idx_student_mentor_status_class_pts`，消除 `Using filesort`（`YES → NO`，`0.0172 ms`）；
     - `Q12a`（CDC 分页）：`0.0556 ms → 0.0459 ms`（`-17.4%`）；
     - `Q13`（导师跨届视图基准查询）：`0.2640 ms`；`Q14`（`fn_student_attendance_rate`）：`0.0001 ms`。

---

### 专项三：后端 Python 路由 SQL 重构与代码瘦身（`-15.1%`）

1. **6 大业务路由全量 SQL 质量治理**：
   - 彻底消除所有路由与服务层中的 `SELECT *`，全部改为显式列名投影，避免不必要大文本列传输及模式变更脆弱性；
   - 将原分散在仪表盘、活动考勤、通知督办、班级档案等路径中的 `17` / `18` / `3N` / `2N+1` 路相关子查询与循环查库，统一合并为单次聚合 CTE（`WITH ...`）或批量 `IN` 查询，大幅降低连接往返与查询延迟；
   - 将学生角色隐私隔离条件（如仅见本人缴费回执、本人报销申请、本人请假单）直接下推至 SQL `WHERE` 子句，替代“全量查出后再由 Python 内存过滤”的旧做法。
2. **公共工具沉淀与代码净化**：
   - 在 `backend/utils.py` 中统一沉淀 **10 个高复用公共工具**（含 `normalize_datetime_str`、`normalize_date_str`、`to_iso`、`to_float`、手机号脱敏与角色身份校验等），清除跨路由重复胶水逻辑。
   - 后端 Python 总代码量由 `15,397` 行降至 **`13,068` 行（净减 `2,329` 行 / `-15.1%`）**，注释行由 `321` 行精简至 **`100` 行**。

---

### 专项四：前端 `frontend/src` 样式收敛、工具沉淀、注释净化与 UI/UX 精修（`-17.2%`）

1. **样式与工具系统收敛**：
   - 提取各视图和工作台中的重复样式块，统一收敛至 `frontend/src/styles/design-system.css` 与 `frontend/src/styles/workbench-shared.css`，降低各 `.vue` 组件 `<style scoped>` 冗余体积；
   - 在 `frontend/src/utils/format.js` 中统一沉淀 **20 个通用格式化与数值处理工具**（含 `formatMoney`、`formatMoneyCompact`、`formatCurrency`、`formatNumber`、`formatPercent`、`formatDate`、`formatDateTime`、`formatShortDate`、`clampNumber` 等），替换各组件内联重复格式化实现。
2. **代码瘦身与全量注释净化**：
   - `frontend/src` 总代码量由 `67,380` 行降至 **`55,777` 行（净减 `11,603` 行 / `-17.2%`）**；
   - 全部 **65 个 `.vue` 文件冗余注释清零**，全前端仅保留 **`35` 行**高信噪比分区与安全边界注释（如本地日期解析防时区漂移说明、XSS 白名单约束）。
3. **UI/UX 自动化审计与红线零违规**：
   - `impeccable detect --json frontend/src` 返回 **`[]`（0 警告）**；
   - `vite build` 生产构建零错误、零警告；
   - 全仓红线扫描零违规：无敏感学业成绩词、无历史虚构地名、无 `transition: all`、无禁用字体 `Inter`、无遗留 `console.log`、无违禁刺眼高亮色；
   - 全站 **6/6 处 `v-html` 渲染点** 全部接入安全清洗链路，杜绝富文本 XSS 风险。

---

## 三、`v10.0.0` 20 轮全栈精修执行台账

| 轮次区间 | 阶段重心 | 核心交付物与实测结果 |
| :---: | :--- | :--- |
| **Rounds 01–04** | 多学期仿真数据扩容设计 | 编写 `scripts/generate_v10_seed.py`（固定种子 `20261219`），将全库从 `4,014` 行扩容至 **`11,210` 行（`+179%`）**、CDC 链扩至 **`245` 条**，确保三届结余精确守恒 `3,460.00 / 4,900.00 / 2,800.00` 且锚点用例 100% 兼容 |
| **Rounds 05–08** | SQL 内核改写与脚本精简 | `01` & `02` SQL 净减 `356` 行（注释 `231 → 26`，`-88.7%`）；`v_mentor_mentee_overview` 引入 `LEFT JOIN LATERAL` 使单导师点查 Q13 提速 **`50.7×`**（`8.72 ms → 0.172 ms`，扫描行 `-98.2%`）；`v_award_poll_leaderboard` 改写为命名窗口 `WINDOW w_poll` |
| **Rounds 09–12** | 后端路由 SQL 与公共工具重构 | 6 大路由消除 `SELECT *`、合并 `17/18/3N/2N+1` 相关子查询为单次聚合 CTE、下推学生隐私过滤至 SQL；沉淀 `backend/utils.py` 10 个工具；后端瘦身 **`-2,329` 行（`-15.1%`）** |
| **Rounds 13–16** | 前端样式/工具收敛与注释净化 | 公共样式收敛至 `design-system.css` 与 `workbench-shared.css`；沉淀 `utils/format.js` 20 个通用工具；65 个 `.vue` 冗余注释清零（全前端仅留 35 行）；前端瘦身 **`-11,603` 行（`-17.2%`）** |
| **Rounds 17–19** | UI/UX 精修与全栈门禁回归 | `impeccable detect` 达成 **`[]`（0 警告）**，`vite build` 零错零警，6/6 `v-html` XSS 清洗核验，六大自动化测试与压测套件 100% PASS |
| **Round 20** | 文档、课程设计报告与总报告封板 | 同步更新 `README.md`、`GOAL_AND_TODO.md`、`DATA_SOURCES_AND_PROVENANCE.md`、课程设计主报告并归档本 `v10.0.0` 20 轮总报告 |

---

## 四、`v10.0.0` 六大自动化验收门禁实测清单（100% PASS）

| 序号 | 验收套件脚本 | 覆盖范围与核心断言 | `v10.0.0` 实测结果 |
| :---: | :--- | :--- | :---: |
| **01** | `python database/verify_db_integrity.py` | 全新单遍导入 `01→02→03` + 24 表（`11,210` 行）/ 46 外键 / 12 索引 / 5 视图 / 15 触发器 / 5 过程 / 3 函数 / 1 事件 / 245 CDC 链 + 13 项沙盒回滚 | **PASS** |
| **02** | `python models/verify_pd_models.py` | SAP PowerDesigner 16.7 CDM/LDM/PDM 跨层对账、UUID 唯一性、零敏感词与 29 画布节点 0 重叠 | **PASS** |
| **03** | `python scripts/verify_concurrency_acid.py --base-url http://127.0.0.1:8000` | 16 线程最后 1 席抢座 / 6 线程防超票 / 8 线程防重审 / 12 线程混合报退死锁折磨 / 零污染复核（`0` 死锁） | **5/5 PASS (`489.7 ms`)** |
| **04** | `python scripts/verify_rbac_boundaries.py --base-url http://127.0.0.1:8000` | 3 角色 × 3 年级 API 越权渗透、安全响应头与学生端隐私隔离边界核验 | **43/43 PASS** |
| **05** | `python scripts/verify_api_workflows.py --base-url http://127.0.0.1:8000` | 学籍注册、PBKDF2 登录、429 限流、全链路 CRUD、45000 拦截、245 条 CDC 链与三届结余回归（0 残留） | **33/33 PASS (0 残留)** |
| **06** | `python scripts/benchmark_explain_v9.py` | MySQL 8.0 `EXPLAIN FORMAT=JSON` + `EXPLAIN ANALYZE` 21 条核心查询在 `11,210` 行全量库上的执行计划基准 | **21/21 PASS** |
