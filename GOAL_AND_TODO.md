# 2026 数据库课程设计（选题 07 · Lab 04）v11.0.0 Production Release 终极目标与里程碑看板

> **平台名称**：深圳大学 · 人工智能（IEEE 荣誉班）班级事务与活动管理平台  
> **联合培养依托**：深圳大学人工智能学院 × 大数据系统计算技术国家工程实验室（BDSC）  
> **覆盖建制**：`2024 级 (IEEE202401 · 60 人)` / `2025 级 (IEEE202501 · 62 人)` / `2026 级 (IEEE202601 · 49 人)`  
> **当前基线版本**：**v11.0.0 Production Release**（Day 1 20 轮全栈精修 + Day 2 15 轮内核硬化 + v10.0.0 20 轮数据扩容与代码净化 + **v11.0.0 15 轮 × 4 子代理全栈精修封板**）

---

## 一、核心质量目标与红线验收状态（v11.0.0 · 全部达成 ✓）

### 1. Lab 04 / 选题 07 不可妥协红线总览
- [x] **三届真实建制名册与师资溯源（100% 真实对齐）**：完整收录 `2024 / 2025 / 2026` 三届在籍本科生共 **171 名**（真实学号与姓名）+ **58 名**在编教职工（专职辅导员 **陆承安** + 57 位学业导师，含执行班主任方致远与三届班主任宋景明、韩修远、苏婉清）；`student.mentor_teacher_id` 采用可空外键（`ON DELETE SET NULL`）忠实还原 6 条导师异动备注（`已换导师` / `导师离职` / `待分配导师`）。
- [x] **100% 零敏感学业成绩隐私合规与纯粹内部班务定位**：聚焦 IEEE 荣誉班内部日常治理；全库 24 表 / **23,049 行**、后端 API 与前端视图零课程分数、零学业成绩排名字段，评优候选人表 `award_candidate` 全面启用非敏感实绩项数列 `milestone_count`（`0 <= milestone_count <= 20`）；全仓 0 违禁词、0 本机路径泄露。
- [x] **MySQL 8.0.40 InnoDB v11.0.0 数据库内核、高阶演练与热备灾备**：
  - 落地 **24 张 BCNF 物理表（257 列，23,049 行全非空记录，较 v9 `4,014` 行增长 `+474.2% / 5.74×`）**、**46 条外键（0 孤儿）**、**41 条 CHECK 约束**、**12 个高频复合/覆盖索引**、**5 个显式列名视图（共 120 列，零 `SELECT *`）**、**15 个触发器**（11 核心风控与自投/停用/归档防删/防超票/防重复终审触发器 + 4 个 JSON 前后镜像 CDC 触发器）、**5 个存储过程**、**3 个存储函数**、**1 个定时事件**（`evt_auto_close_expired_activities`）；
  - **`529` 条连续 SHA-256 哈希链审计日志**（`sys_audit_change_log`，创世 `#1` 至 `#529` 0 断点）、**`password_hash VARCHAR(255)` PBKDF2-SHA256 加盐认证**、**三届实时结余 `7,800.00 / 4,590.00 / 1,760.00` 精确守恒**（跨 25 个自然月共 863 笔流水）；
  - 同库 A/B 实测：`v_mentor_mentee_overview` `LATERAL+JOIN_ORDER+NO_BNL` 提速 **`36.1× / 15.0×`**、`Q10 STRAIGHT_JOIN` 提速 **`35.0×`**、`v_award_poll_leaderboard` 条件下推 + 命名窗口提速 **`24.4×`**，21 条核心查询全部 **`< 3.16 ms`**（中位 `0.1130 ms`）；
  - 交付 **15 题高阶 SQL 演练集** `database/04_advanced_queries_showcase.sql`、**热备还原与 25/25 原生三角色 RBAC 验证** `database/05_backup_recovery_and_rbac_demo.sql` / `scripts/backup_restore_verify.py`（**3/3 PASS**）及 **15/15 项沙盒回滚核验** `database/verify_db_integrity.py`。
- [x] **SAP PowerDesigner 16.7 原生三层模型对齐**：`models/IEEE_Class_Affairs_Platform.{cdm,ldm,pdm}` 严格映射 24 张物理表（257 列）、5 视图（120 列）、46 外键与 12 个复合索引（CDM 24 / LDM 24 / PDM 29 画布节点），通过 `models/verify_pd_models.py` 跨层一致性、零重叠布局与零敏感词自动化审计。
- [x] **严格三角色页面与工作台隔离（SoD + RBAC + 列级权限闭环）**：
  - **普通学生端（`Student`）**：`StudentWorkbench.vue`（24 刻度 SVG 圆环与动态遥测）+ `StudentFeeApplyWorkspace.vue` 专用隔离班费缴费/个人报销工作区（SQL 层隐私下推，零暴露全班账本），支持 `PUT /api/auth/profile` 列级白名单自助更新（学生越权改 `office_location` 拦截 `403`）；
  - **班委端（`Committee`）**：`CommitteeWorkbench.vue` 班级事务执行舱 + `FeeRosterPanel.vue` 班费收缴批次确认与跨 25 个月全班透明流水，严守职责分离（SoD）；
  - **教师督导端（`Teacher`）**：`TeacherWorkbench.vue` 跨 `2024 / 2025 / 2026` 三届督导总览、顶栏三届瞬切、“仅看我指导的学生”过滤视角、预算审批与报销终审核销、请假审批及评优资格审查。
- [x] **5 轮 Fancy UI 动效精修、零告警门禁与 Playwright 236 态深测**：
  - 交付物理级动效引擎（`useMotion.js` / `usePrecisionTilt.js` / `useDraftingSpotlight.js`）、12 腔室海螺磁吸灯箱、四身份动态遥测与 24 刻度 SVG 圆环、ECharts 磨砂流光与 3D 拔地天际线、3D 微箔通行证、电子凭证盖印、分栏阅读进度条与 3D 荣誉名片；
  - `impeccable detect --json frontend/src` 返回 **`[]`（0 警告）**，全站 0 `transition: all` / 0 `bounce-easing` / 6/6 `v-html` XSS 清洗 / `vite build` 零错零警；
  - `scripts/audit_ui_geometry.py` 完成 Playwright **236 态 + 12 图灯箱 + `prefers-reduced-motion`** 无障碍实机深测，抓出并修复小数点跳光标、催办角标撑宽与 41 字研究方向标签裁切；
  - 28 组核心 API 在 23,049 行下 **100% HTTP 200**，最高中位延迟仅 **`59.82 ms`**。
- [x] **完整工程文档、性能基准与交付体系**：交付 [`docs/OPTIMIZATION_15_ROUNDS_V11_REPORT.md`](./docs/OPTIMIZATION_15_ROUNDS_V11_REPORT.md)、[`docs/OPTIMIZATION_20_ROUNDS_V10_POLISH_REPORT.md`](./docs/OPTIMIZATION_20_ROUNDS_V10_POLISH_REPORT.md)、[`docs/DATA_SOURCES_AND_PROVENANCE.md`](./docs/DATA_SOURCES_AND_PROVENANCE.md)、[`docs/DB_QUERY_PERFORMANCE_REPORT.md`](./docs/DB_QUERY_PERFORMANCE_REPORT.md)、[`docs/OPTIMIZATION_DAY2_15_ROUNDS_V9_REPORT.md`](./docs/OPTIMIZATION_DAY2_15_ROUNDS_V9_REPORT.md)、[`docs/OPTIMIZATION_20_ROUNDS_REPORT.md`](./docs/OPTIMIZATION_20_ROUNDS_REPORT.md)、[`docs/数据库课程设计报告_IEEE班级事务与活动管理平台.md`](./docs/数据库课程设计报告_IEEE班级事务与活动管理平台.md)、[`docs/UI_DESIGN_SPEC.md`](./docs/UI_DESIGN_SPEC.md)、[`docs/PowerDesigner操作与截图导出保姆级指南.md`](./docs/PowerDesigner操作与截图导出保姆级指南.md)、[`docs/5分钟系统展示视频_分镜脚本与逐字演讲稿.md`](./docs/5分钟系统展示视频_分镜脚本与逐字演讲稿.md) 与 [`README.md`](./README.md)。

---

## 二、Day 1 · 20 轮全栈演进与架构基线里程碑（`v7.0.0 → v8.0.0` · 20/20 Completed ✓）

### Phase 1（Rounds 1–5）：核心架构确立、PD 三层建模与数据库内核基线
- [x] **Round 1–2（数据库 Schema 与内核编程落地）**：完成 `database/01_schema_tables.sql` 与 `02_views_triggers_procs.sql` 初版设计，确立 3NF/BCNF 关系模式、外键级联策略、`FOR UPDATE` 并发防超卖锁与 `SQLSTATE '45000'` 触发器拦截体系。
- [x] **Round 3–4（PowerDesigner 16.7 与 FastAPI/Vue 底座）**：构建原生 `.cdm` / `.ldm` / `.pdm` 三层模型与确定性校验脚本 `models/verify_pd_models.py`；搭建 FastAPI 六域路由、`ContextVar` SQL 追踪器与 Vue 3 + Vite 6 + ECharts 5 前端框架。
- [x] **Round 5（可回退快照与全链路回归基线）**：上线 `scripts/snapshot_and_rollback.py` 实现 Git Tag + MySQL 全量快照备份与一键回退，固化初始基准线。

### Phase 2（Rounds 6–10）：三届真实建制重构、零敏感学业成绩隐私升级与 CDC 审计链
- [x] **Round 6–7（2024/2025/2026 三届 171 名学生 + 58 位教职工真实落地）**：导入三届完整学籍名册、辅导员陆承安与 57 位实名学业导师，保留 6 条真实导师异动状态，扩展种子数据至 `4,014` 行全非空记录。
- [x] **Round 8（零敏感学业成绩隐私架构改造）**：全库移除所有敏感学业成绩/分数排名列，重构 `award_candidate.milestone_count`、`v_award_poll_leaderboard`、后端评优接口及前端档案视图，通过自动化零敏感词扫描。
- [x] **Round 9–10（SHA-256 防篡改 CDC 审计链与内核扩展）**：新增 `sys_audit_change_log` 与 4 个 JSON 前后镜像 CDC 触发器（初版基准态 `83` 条首尾相连哈希链），补齐第 8 复合索引 `idx_activity_status_endtime`、第 5 存储过程 `sp_auto_close_expired_activities`、2 个存储函数及定时事件 `evt_auto_close_expired_activities`。

### Phase 3（Rounds 11–15）：严格三角色工作台拆分、SZU 建筑几何 UI 与校园实景整合
- [x] **Round 11–12（三角色工作台与班费页面彻底隔离）**：拆分出 `StudentWorkbench.vue`、`CommitteeWorkbench.vue` 与 `TeacherWorkbench.vue`，新增学生端专属 `StudentFeeApplyWorkspace.vue` 与班委端 `FeeRosterPanel.vue`，教师端支持 `2024/2025/2026` 三届一键切换与“仅看我指导的学生”过滤。
- [x] **Round 13–14（SZU Wine × Oxford Navy 设计令牌与三方官方徽标）**：提炼 `tokens.css` 退饱和深大酒红（`#7A0C35`）× 牛津石板海蓝（`#182F53`）建筑几何视觉系统，优化 82px 报头在 `1440px/1280px` 下的零裁切响应式排版，并突出展示三方原色徽标。
- [x] **Round 15（WelcomePortal 海螺螺旋画廊与全屏实景灯箱）**：完成 `ConchSpiralGallery.vue` 与 `szuCampusPhotos.js`，整合粤海/沧海/丽湖三校区实景摄影，支持对数螺线展开动画、`prefers-reduced-motion` 降级与全屏灯箱浏览。

### Phase 4（Rounds 16–20）：自动化渗透验收、文档溯源闭环与仓库工程卫生整理
- [x] **Round 16–17（双自动化 API 验收套件与真机走查）**：交付并跑通 `scripts/verify_rbac_boundaries.py` 与 `scripts/verify_api_workflows.py`（自动清理零残留）。
- [x] **Round 18–20（数据溯源台账、部署指南与 v8.0.0 封板）**：编制 `docs/DATA_SOURCES_AND_PROVENANCE.md` 与 20 轮台账，完善 `.gitignore` 与全仓文档同步。

---

## 三、Day 2 · `v9.0.0` 数据库内核硬化、性能实证与 16 线程 ACID 压测里程碑（`v8.0.0 → v9.0.0` · 15/15 Completed ✓）

- [x] **Day-2 Rounds 1–3（全库 `EXPLAIN ANALYZE` 热点画像与 4 个新复合/覆盖索引）**：落地 `idx_student_mentor_status_class_pts`、`idx_fee_payment_batch_status`、`idx_expense_claim_status_created`、`idx_award_vote_voter_cand` 共 **12 个复合索引**，实现 `Q04` Derived Condition Pushdown、`Q07`/`Q09b` 消除 `Using filesort`、`Q10` 消除临时表。
- [x] **Day-2 Rounds 4–6（跨三届导师视图、出勤率存储函数与 RBAC 细粒度扩权）**：新增第 5 视图 **`v_mentor_mentee_overview`**（21 列，共 **5 视图 / 120 列**，RBAC 独占授予 `role_teacher`）与第 3 存储函数 **`fn_student_attendance_rate`**。
- [x] **Day-2 Rounds 7–9（认证安全硬化、防并发重审触发器与 `TEST 13` 沙盒闭环）**：将 `password_hash` 升级为 **`VARCHAR(255)` PBKDF2-SHA256**（120,000 轮加盐迭代），落地 `LoginRateLimiter`（HTTP `429`）与 `SecurityHeadersMiddleware`，加固 `trg_before_expense_claim_approve` 并发重复审批拦截并扩充 `verify_db_integrity.py` 至 **13/13 项沙盒回滚核验**。
- [x] **Day-2 Rounds 10–12（16 线程 ACID 并发与零死锁折磨测试）**：交付并跑通 `scripts/verify_concurrency_acid.py` 五大门禁压测，全线 `0` 次 MySQL 1213 死锁。
- [x] **Day-2 Rounds 13–15（前端模块化拆解、`Impeccable` 清零与 PD v9 模型同步）**：6 大单体视图拆解为 14 个子组件，同步升级 `.cdm / .ldm / .pdm`（29 画布节点 0 重叠）。

---

## 四、`v10.0.0` 20 轮全栈精修、数据扩容与代码净化里程碑（`v9.0.0 → v10.0.0` · 20/20 Completed ✓）

- [x] **v10 Rounds 1–4（确定性多学期仿真数据扩容 `+179%`）**：新建 `scripts/generate_v10_seed.py`（固定种子 `20261219`），将全库由 `4,014` 行扩容至 **`11,210` 行**、**245 条连续 SHA-256 CDC 链**，三届实时结余守恒 `3,460.00 / 4,900.00 / 2,800.00` 元。
- [x] **v10 Rounds 5–8（MySQL 8.0 视图高级改写与 DDL 瘦身）**：`01_schema_tables.sql` & `02_views_triggers_procs.sql` 净精简 `356` 行（注释 `231 → 26`，`-88.7%`）；`v_mentor_mentee_overview` 引入 `LEFT JOIN LATERAL` 使单导师点查提速 `50.7×`；`v_award_poll_leaderboard` 改写为命名窗口 `WINDOW w_poll`。
- [x] **v10 Rounds 9–12（后端 6 大路由 SQL 优化与代码瘦身 `-15.1%`）**：6 大路由消除 `SELECT *`、合并多路相关子查询为单次聚合 CTE、下推学生隐私隔离条件至 SQL；沉淀 `backend/utils.py` 10 个公共工具，后端净减 `2,329` 行。
- [x] **v10 Rounds 13–16（前端样式/工具收敛与注释净化 `-17.2%`）**：公共样式收敛至 `design-system.css` 与 `workbench-shared.css`，沉淀 `utils/format.js` 20 个工具，65 个 `.vue` 冗余注释清零，前端净减 `11,603` 行。
- [x] **v10 Rounds 17–20（UI 零告警门禁与 v10.0.0 封板）**：`impeccable detect` 达成 **`[]`（0 警告）**，`vite build` 零错零警，6/6 `v-html` XSS 清洗，归档 [`docs/OPTIMIZATION_20_ROUNDS_V10_POLISH_REPORT.md`](./docs/OPTIMIZATION_20_ROUNDS_V10_POLISH_REPORT.md)。

---

## 五、`v11.0.0` 15 轮全栈精修、数据再扩容、灾备 RBAC 与 Fancy UI 里程碑（`v10.0.0 → v11.0.0` · 15/15 Completed ✓）

- [x] **v11 Rounds 1–3（数据扩容 `11,210 → 23,049` 行与 529 条 CDC 链）**：扩展 `scripts/generate_v10_seed.py` 至 **`23,049` 行**（较 v9 `4,014` 行增长 **`+474.2% / 5.74×`**）、**`529` 条连续 SHA-256 CDC 链**（0 断点），三届班费专户跨 25 个自然月 863 笔流水实时结余精确守恒 **`7,800.00 / 4,590.00 / 1,760.00`** 元。
- [x] **v11 Rounds 4–6（MySQL 8.0 同库 A/B 提速与 15 题高阶 SQL 演练集）**：`v_mentor_mentee_overview` 引入 `LATERAL + JOIN_ORDER(s, ci) + NO_BNL(ci)` 实现同库 **`36.1× / 15.0×`** 提速，`Q10 STRAIGHT_JOIN` 提速 **`35.0×`**，`v_award_poll_leaderboard` 条件下推 + 命名窗口提速 **`24.4×`**，21 条查询全部 **`< 3.16 ms`**（中位 `0.1130 ms`）；交付 15 题纯只读高阶 SQL 演练集 `database/04_advanced_queries_showcase.sql`。
- [x] **v11 Rounds 7–9（热备还原、25/25 原生 RBAC、15/15 沙盒与个人资料列级权限闭环）**：交付 `database/05_backup_recovery_and_rbac_demo.sql` 与 `scripts/backup_restore_verify.py`（**3/3 PASS**，含 `mysqldump` 沙盒全量还原对账、`SAVEPOINT` 灾备回滚与 **25/25** 原生三角色授权/实连拦截）；`database/verify_db_integrity.py` 扩展至 **15/15 项沙盒**（新增候选人自投 1644 与停用账号报名 1644 拦截）并消除一切本机路径硬编码；落地 `PUT /api/auth/profile` 列级权限与校验闭环，推动 `verify_api_workflows.py` 达成 **39/39 PASS**。
- [x] **v11 Rounds 10–14（5 轮 Fancy UI 与高阶动效专项）**：完成物理级动效引擎（`useMotion` / `usePrecisionTilt` / `useDraftingSpotlight`）、欢迎门户与 12 腔室海螺磁吸灯箱、四身份动态遥测与 24 刻度 SVG 圆环、ECharts 磨砂流光与 3D 拔地天际线、3D 微箔通行证 / 电子凭证盖印 / 分栏阅读进度条 / 3D 荣誉名片；保持 `impeccable detect` **`[]`（0 警告）**、全站 0 `transition: all`、0 `bounce-easing`、6/6 `v-html` XSS 清洗。
- [x] **v11 Round 15（Playwright 236 态深测、28 组 API 延迟实证与 v11.0.0 封板）**：新建 `scripts/audit_ui_geometry.py` 完成 4 视口 × 5 身份 **236 态 + 12 图灯箱 + `prefers-reduced-motion`** 实机深测，抓出并修复 `<input type="number">` 小数点跳光标、催办角标 `scale` 撑宽与 41 字研究方向标签裁切；28 组核心 API 在 `23,049` 行库下 **100% HTTP 200** 且最高中位延迟仅 **`59.82 ms`**；归档 [`docs/OPTIMIZATION_15_ROUNDS_V11_REPORT.md`](./docs/OPTIMIZATION_15_ROUNDS_V11_REPORT.md) 并完成全仓 0 违禁词 / 0 本机路径封板。

---

## 六、交付前七大自动化核验套件清单（`v11.0.0` · 100% PASS）

```powershell
# 1. MySQL 8.0 单遍导入与 24 表 / 23,049 行 / 46 FK / 12 索引 / 5 视图 / 3 函数 / 15 触发器 / 529 CDC / 15 项沙盒回滚核验 [15/15 PASS]
python database/verify_db_integrity.py

# 2. PowerDesigner 16.7 三层模型 (.cdm / .ldm / .pdm) 跨层一致性、0 重叠与零敏感词核验 [PASS]
python models/verify_pd_models.py

# 3. 全库热备沙盒还原 + SAVEPOINT 灾备回滚 + 25/25 原生三角色 RBAC 授权与实连越权拦截（零残留）[3/3 PASS]
python scripts/backup_restore_verify.py

# 4. 3 角色 × 3 年级 API RBAC 越权防护与零敏感学业成绩隐私边界校验（需先启动 uvicorn）[43/43 PASS]
python scripts/verify_rbac_boundaries.py --base-url http://127.0.0.1:8000

# 5. 端到端 CRUD、触发器 45000 拦截、529 条 CDC 链、三届班费平衡与 PUT /api/auth/profile 列级权限回归（零残留）[39/39 PASS]
python scripts/verify_api_workflows.py --base-url http://127.0.0.1:8000

# 6. 16 线程 ACID 并发抢座/超投/重审/12 线程死锁折磨压测与零污染门禁（0 死锁）[5/5 PASS]
python scripts/verify_concurrency_acid.py --base-url http://127.0.0.1:8000

# 7. 23,049 行扩容库 21 条核心查询 EXPLAIN ANALYZE（全 < 3.16 ms）与 4 组同库 A/B 提速实测 [21/21 PASS]
python scripts/benchmark_explain_v9.py

# [可选前端几何深测] Playwright 4 视口 × 5 身份 236 态 + 12 图灯箱 + prefers-reduced-motion 实机审计 [236/236 PASS]
python scripts/audit_ui_geometry.py
```
