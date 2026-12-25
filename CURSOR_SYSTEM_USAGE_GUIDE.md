# 深圳大学人工智能学院 × BDSC IEEE 荣誉班班级事务与活动管理平台（v12.0.0）— 系统使用与开发指南（Cursor 专用）

> 本文档面向 **Cursor** 及接手本仓库的开发者/评审者，提供整套系统的**快速启动、账号角色、全功能使用路径、目录与源码定位、数据库内核对象、验收命令及二次开发红线**。可直接将本文件作为上下文发送给 Cursor。

---

## 1. 系统简介与技术栈

- **课程与选题**：深圳大学《数据库系统》实验 4 — 选题 07《班级事务与活动管理平台》（B 生活类）
- **服务对象**：深圳大学人工智能学院 × 大数据系统计算技术国家工程实验室（BDSC）2024 / 2025 / 2026 级人工智能（IEEE 荣誉班）内部班级事务管理（明确与学院新闻官网分离）
- **GitHub 仓库**：`https://github.com/Csh0601/database-homework`
- **技术栈**：
  - **数据库**：MySQL 8.0.40（`InnoDB`、`utf8mb4_0900_ai_ci`、`binlog=ROW`、`REPEATABLE-READ`）
  - **建模工具**：PowerDesigner 16.7（`CDM → LDM → PDM → SQL` 三层全链路同步）
  - **后端**：Python 3.10+、FastAPI、Uvicorn、PyMySQL（LIFO 连接池 `maxsize=24`）、JWT（HS256）
  - **前端**：Vue 3、Vite 6、ECharts 5（SPA 打包输出至 `frontend/dist`，由 FastAPI 直接托管）
  - **部署方式**：Windows/Unix 一键脚本、Docker Compose

---

## 2. 仓库目录与核心源码定位

```text
bigwork/
├── .env.example                          # 环境变量模板（复制到 .env 使用）
├── requirements.txt                      # Python 后端依赖
├── Dockerfile / docker-compose.yml       # 容器化部署配置（MySQL 8.0 + App）
├── start_windows.ps1 / start_platform.bat# Windows 一键初始化并启动脚本
├── start_unix.sh                         # Linux / macOS 一键启动脚本
├── <学号><姓名>实验4.docx / .pdf         # 本地实验四报告（已在 .gitignore 排除，不上传公开仓库）
│
├── models/                               # PowerDesigner 16.7 三层建模文件
│   ├── IEEE_Class_Affairs_Platform.cdm   # 概念数据模型（24 实体 + 2 Merise 关联）
│   ├── IEEE_Class_Affairs_Platform.ldm   # 逻辑数据模型（26 表 / 51 外键 / BCNF）
│   ├── IEEE_Class_Affairs_Platform.pdm   # 物理数据模型（MySQL 8.0 + 5 视图 + 32 索引）
│   ├── generate_pd_models.py             # 模型同步生成脚本
│   └── verify_pd_models.py               # 三层模型与 SQL 一致性自动化校验
│
├── database/                             # MySQL 8.0 核心 SQL 脚本与验收
│   ├── 01_schema_tables.sql              # 26 张 BCNF 表、51 FK、51 CHECK、4 生成列、32 索引
│   ├── 02_views_triggers_procs.sql       # 5 视图、23 触发器、8 存储过程、3 函数、1 定时事件
│   ├── 03_seed_realistic_data.sql        # 23,689 行全脱敏虚拟业务数据（含 848 条 CDC 链）
│   ├── 04_advanced_queries_showcase.sql  # Q01-Q18 高阶 SQL（OLAP/窗口函数/EXPLAIN ANALYZE）
│   ├── 05_backup_recovery_and_rbac_demo.sql # 备份恢复与 3 类原生 RBAC 角色授权脚本
│   └── verify_db_integrity.py            # 数据库 18 项全量沙盒完整性验收脚本
│
├── backend/                              # FastAPI 后端服务
│   ├── main.py                           # 应用入口、CORS、/api/health/ready 探针、托管 frontend/dist
│   ├── db.py                             # MySQL LIFO 连接池、事务上下文、SQL Trace 追踪
│   ├── auth.py                           # JWT 签发校验、角色守卫、密码哈希
│   ├── utils.py                          # 通用工具函数
│   ├── routers/                          # 7 个业务路由模块
│   │   ├── dashboard_auth.py             # 登录、新生学籍注册、三角色工作台、全局检索 Ctrl+K
│   │   ├── activities_checkin.py         # 01 活动 CRUD/报名上限/候补 + 02 签到投屏/考勤结算
│   │   ├── finance_budget.py             # 03 班费专户/预算/报销审批(1644 拦截)/收缴/OLAP/CDC 核验
│   │   ├── affairs_governance.py         # 04 通知已读 + 05 请假销假 + 06 评优投票 + 07 公告总结
│   │   ├── mentor_guidance.py            # 学业导师一对一约谈与辅导员匿名覆盖率督导
│   │   ├── chronicle_dossier.py          # 班级数字年鉴、个人五维成长档案、电子成绩单验真
│   │   └── kernel_lab.py                 # 数据库内核状态与审计自检接口
│   └── services/                         # 领域服务（缓存失效、年鉴、财务汇总、限流、内核审计）
│
├── frontend/                             # Vue 3 + Vite 6 + ECharts 5 前端源码
│   ├── package.json / vite.config.js     # 前端构建配置
│   ├── dist/                             # 生产构建产物（FastAPI 默认挂载此目录）
│   └── src/
│       ├── views/                        # 9 个主业务页面
│       │   ├── WelcomePortalView.vue     # 欢迎门户（三方原色 Logo + 20 图海螺画廊）
│       │   ├── DashboardView.vue         # 角色分流工作台（学生/班委/辅导员/学术导师）
│       │   ├── ActivitiesView.vue        # 01/02 活动报名、上限候补、考勤与投屏签到
│       │   ├── FinanceView.vue           # 03 学生班费申请隔离 vs 班委/教师专户管理
│       │   ├── NoticesView.vue           # 04 分级通知双栏签收、已读率统计与未读催办
│       │   ├── LeaveView.vue             # 05 请假申请、导师关联、双通道销假与逾期预警
│       │   ├── VotingView.vue            # 06 无绩点匿名评优投票、候选人对比与防自投
│       │   ├── AnnouncementsView.vue     # 07 班级公告与活动 1:1 复盘总结
│       │   └── ClassChronicleView.vue    # 班级数字年鉴与个人五维成长档案
│       └── components/                   # 模块化业务组件
│           ├── TriggerInterceptModal.vue # MySQL 1644 触发器拦截可视化弹窗（含规则明细）
│           ├── CommandPalette.vue        # Ctrl+K 五路中文 NGRAM 全文检索弹窗
│           ├── activities/CheckinProjectorModal.vue # 现场 6 位口令签到投屏大屏
│           └── ...                       # 按业务域拆分的子组件（finance/dashboard/mentoring等）
│
├── scripts/                              # 运维、初始化与自动化测试脚本
│   ├── init_database.py                  # 纯 PyMySQL 零 CLI 依赖一键建库灌数脚本（支持 --force）
│   ├── backup_restore_verify.py          # 热备份、沙盒还原、SAVEPOINT 与 3 角色 RBAC 验收
│   ├── audit_ui_geometry.py              # Playwright 四视口 × 五角色 UI 几何防重叠/溢出巡检
│   ├── verify_api_workflows.py           # 后端接口业务流自动化测试
│   ├── verify_rbac_boundaries.py         # RBAC 权限越权边界测试
│   └── verify_concurrency_acid.py        # 并发与 ACID 事务一致性测试
│
├── demo_video_practical/                 # 朴实全功能演示视频（无 Blender，04:32）
│   ├── szu_ieee_lab04_demo_1080p30.mp4   # 最终 1080p30 成片
│   └── szu_ieee_lab04_demo_1080p30.zh.srt# 同步中文字幕
└── report_lab04/                         # 实验四报告生成脚本与高清图表/截图资产
```

---

## 3. 环境配置与快速启动

### 3.1 环境变量配置（`.env`）

复制 `.env.example` 为根目录 `.env`（或 `backend/.env`），按本机 MySQL 8.0 配置修改：

```env
APP_ENV=development
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=你的MySQL密码（本机若无密码可留空）
DB_NAME=class_affairs_db
DB_CHARSET=utf8mb4
APP_HOST=127.0.0.1
APP_PORT=8000
```

> 配置读取优先级：`进程环境变量 > backend/.env > 根目录 .env > 内置默认值`。切勿将含真实密码的 `.env` 提交到 Git。

### 3.2 方式一：本地一键启动（推荐）

- **Windows（PowerShell）**：
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\start_windows.ps1
  ```
- **Linux / macOS**：
  ```bash
  chmod +x start_unix.sh && ./start_unix.sh
  ```

启动成功后访问：`http://127.0.0.1:8000`
健康探针：`http://127.0.0.1:8000/api/health/ready`（返回 `"status": "ready"` 及 `class_info=3, student=171, teacher=58`）。

### 3.3 方式二：手动分步启动（适合 Cursor 调试开发）

```powershell
# 1. 安装后端 Python 依赖
pip install -r requirements.txt

# 2. 初始化 / 重置数据库（纯 PyMySQL 执行 01/02/03/05 脚本，恢复 23,689 行基线）
python scripts/init_database.py --force

# 3. 启动后端服务（默认同时托管 frontend/dist 静态页面）
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

如需**修改前端源码并实时热更新开发**：

```powershell
cd frontend
npm install
npm run dev          # Vite 开发服务器（自动代理 /api 到 127.0.0.1:8000）
```

> **重要**：修改 `frontend/src/` 后，若通过 `http://127.0.0.1:8000` 访问，**必须重新执行构建**：
> ```powershell
> cd frontend; npm run build
> ```

### 3.4 方式三：Docker Compose 容器化启动

```bash
docker compose up -d --build
```

容器编排包含 MySQL 8.0 与 FastAPI + Vue 3 完整服务，默认暴露 `8000` 端口。

---

## 4. 演示账号与四角色功能使用指南

系统严格实现 **三类用户（学生、班委、教师）+ 学术导师细分视角** 的前后端双重 RBAC 权限隔离。所有虚拟脱敏演示账号的统一默认密码均为 **`123456`**（登录接口含防暴力破解限流：连续输错 8 次触发临时锁定，请使用准确密码）。

| 角色身份 | 演示账号 | 虚拟姓名 | 管辖范围与权限边界（职责分离 SoD） |
| :--- | :--- | :--- | :--- |
| **学生** | `2024150065` | 许明川 | 2024 级 IEEE 荣誉班学生（绑定的学业导师：`程砚秋`）。仅见「班费申请」（缴费与个人报销），**严禁访问**班费管理/审批/流水与通知已读率排行 |
| **班委（管理员）** | `2024401016` | 顾景行 | 2024 级班长。可发布/管理活动与现场口令签到、管理本班预算/收缴名册/报销台账/OLAP 决算、查看通知已读率并一键催办、管理公告与班级年鉴；**不可**审批或修改他人终审结果、不可删改流水 |
| **教师 · 专职辅导员** | `T2024001` | 陆承安 | **跨 2024 / 2025 / 2026 三届一键切换**（共 171 名学生、三大班费专户）。具备请假终审与逾期督导、报销终审（含超预算 1644 触发器校验）、评优候选人资格审查、导师约谈**匿名覆盖率督导**（仅看覆盖率，屏蔽私密纪要） |
| **教师 · 学术导师** | `T2024007` | 程砚秋 | **跨三届 5 名指导学生名册**。仅可查看并管理本人名下学生（`student.mentor_teacher_id`）的学业约谈预约、约谈纪要与关联请假提醒，不可越权查看全班财务或他人指导学生 |

> **新生注册入口**：在统一登录页点击「新转入同学注册激活 →」可打开新生学籍自助建档表单（按届别绑定 `class_id`，由数据库 `uk_student_no` 唯一索引校验学号防重）。

---

## 5. 七大核心业务功能与关键演示样本速查

系统内置了精确构造的典型样本数据，可直接用于功能验证、调试或答辩演示：

1. **01 活动发布与报名上限（核心建模点：`报名上限`）**
   - **学生端（`2024150065`）** → `活动报名`：
     - **活动 `#5`**（南山高新园校友工作坊）：当前 **`15/15` 已满员**，底部显示「加入候补（当前 5 人排队）」，由 `chk_act_max_participants`、`trg_before_activity_reg_insert` 与存储过程 `sp_register_activity_safe` / `sp_promote_waitlist_safe` 保证高并发不超员与 FIFO 顺位递补。
     - **活动 `#6`**：当前 **`7/8` 开放报名**（剩 1 个名额）。
   - **班委端（`2024401016`）** → `活动组织` → 点击「发起活动」可配置 `max_participants` 报名上限；历史已结算活动受 `trg_before_activity_delete` 保护禁止误删。

2. **02 活动签到与考勤结算**
   - **班委端（`2024401016`）** → `活动组织` → 选择 **活动 `#40`**（2024 级 IEEE 顶会论文精读会第 2 期）→ 点击「签到投屏」，打开 `CheckinProjectorModal`，实时展示 6 位动态签到口令 **`244 · 088`** 与签到进度 **`32 / 40 (80%)`**。
   - **公假免签联动**：调用 `sp_settle_activity_attendance` 结算考勤时，自动关联 `leave_request` 将已获批请假学生标记为公假免签。

3. **03 班费账户与收支预算（核心建模点：`班费约束`）**
   - **三届专户精确基线守恒（0 误差）**：
     - 2024 级专户 `#1`：期初 `¥1,200` + 班费收入 `¥23,300` - 报销 `¥16,700` = **结余 `¥7,800.00`**
     - 2025 级专户 `#2`：期初 `¥800` + 班费收入 `¥19,340` - 报销 `¥15,550` = **结余 `¥4,590.00`**
     - 2026 级专户 `#3`：期初 `¥500` + 班费收入 `¥12,830` - 报销 `¥11,570` = **结余 `¥1,760.00`**
   - **学生端（`2024150065`）** → `班费申请`：仅展示本人待缴批次与个人报销申请，不暴露专户总账与资金流水。
   - **班委端（`2024401016`）** → `班费管理`：包含「专户平衡条与预算矩阵」「报销审批台账」「班费收缴名册」「月度决算（`GROUP BY ... WITH ROLLUP`）」「账实核验（`848 / 848` 条 SHA-256 CDC 防篡改链校验）」。
   - **超预算 `1644` 触发器实时硬拦截实测（强烈推荐体验）**：
     - 登录 **辅导员（`T2024001`）** → `经费审批` → `报销单据终审` → 定位 **报销单 `#9`（`CLM2026120601`，申请 `¥180.00`，关联预算 `#2` 仅剩 `¥120.00`，超支 `¥60.00`）** → 点击「超额核销」→「仍尝试批准」。
     - MySQL `trg_before_expense_claim_approve` 触发器按固定加锁顺序（先锁专户再锁预算）拦截并抛出 `SQLSTATE '45000'` / 错误码 `1644`，前端自动弹出 `TriggerInterceptModal` 展示完整数据库规则校验明细，且**事务原子回滚（0 脏数据）**。

4. **04 通知与已读签收**
   - **学生端**：`班级通知` 双栏阅读 41 条分级通知（紧急/重要/常规），一键签收写入 `notice_read`。
   - **班委/辅导员端**：展示全班签收率（2024 级平均 `94.8%`）ECharts 分布图，打开未读名单抽屉精准催办（由 `v_notice_unread_tracker` 视图与 `fn_notice_confirm_rate` 函数驱动）。

5. **05 请假审批与双通道销假**
   - **学生端**：提交请假自动关联学业导师外键 `student.mentor_teacher_id`，支持自助销假。
   - **辅导员端**：展示月度请假趋势图、**逾期未销假预警（3 项）**，支持审批与教师确认销假（`sp_report_back_leave_safe` 禁止跳审直转 `REPORTED_BACK`）。

6. **06 无绩点匿名评优投票**
   - 系统严禁采集敏感绩点，以活动参与、志愿、科研与贡献度客观评议。
   - 支待候选人自荐、辅导员资格审查、候选人对比抽屉，由 `trg_before_award_vote_insert` 强制拦截**超票数投票**与**候选人自投**（`1644`）。

7. **07 公告、活动 1:1 总结、班级年鉴与扩展能力**
   - `公告与总结`：班级公告与 `activity_summary`（1:1 活动复盘总结）。
   - `班级年鉴` / `个人档案`：结构化时间轴与五维成长雷达图（无 GPA）。
   - **全局快捷检索**：任意业务页面按 **`Ctrl+K`** 打开 `CommandPalette`，实时触发 5 张表的中文 `ngram` FULLTEXT 全文检索（可输入 `科研` 或 `IEEE` 测试）。

---

## 6. 数据库内核对象速查（`class_affairs_db`）

- **26 张严格 BCNF 物理表**（`290` 列、`23,689` 行、`51` 外键 0 孤儿、`51` CHECK 约束、`4` 个生成列）
- **5 个显式视图（共 122 列）**：`v_activity_overview`、`v_class_fund_transparency`、`v_notice_unread_tracker`、`v_award_poll_leaderboard`、`v_mentor_mentee_overview`
- **32 个优化索引**：`27` 个复合覆盖索引 + `5` 个中文 `ngram` FULLTEXT 索引（`ft_activity_search`、`ft_announce_search`、`ft_claim_search`、`ft_leave_search`、`ft_notice_search`）
- **23 个触发器**：覆盖报名上限、候补强约束、预算硬拦截、流水只追加防删改、评优限票防自投、请假状态机与 848 条 SHA-256 CDC 防篡改审计链
- **8 个存储过程 + 3 个函数 + 1 个定时事件**：含 `sp_register_activity_safe`、`sp_promote_waitlist_safe`、`sp_settle_activity_attendance`、`sp_confirm_fee_payment`、`sp_student_engagement_ranking`、`sp_auto_close_expired_activities`、`sp_report_back_leave_safe`、`sp_cancel_consultation_safe` 等
- **3 类原生 MySQL RBAC 角色**：`role_student`（35 项授权）、`role_committee`（24 项授权）、`role_teacher`（39 项授权），列级隔离 `password_hash`、`award_vote` 与 `sys_audit_change_log`

---

## 7. 常用验证、运维与数据重置命令

> **PowerShell 5.1 提示**：在 Windows PowerShell 5.1 中不要使用 `&&` 连接命令，请使用分号 `;` 或 `if ($LASTEXITCODE -eq 0) { ... }`。

```powershell
# 1. 一键重置数据库至干净的 23,689 行 / 848 CDC 基线（实操测试产生脏数据时使用）
python scripts/init_database.py --force

# 2. 数据库全量完整性验收（26 表 / 51 外键 / 三专户守恒 / 848 CDC / 18 项触发器沙盒测试）
python database/verify_db_integrity.py --skip-import

# 3. 热备份、沙盒还原、SAVEPOINT 回滚与三角色原生 RBAC 16/16 越权拦截验收
python scripts/backup_restore_verify.py

# 4. PowerDesigner CDM / LDM / PDM 三层模型与 SQL 一致性校验
python models/verify_pd_models.py

# 5. 前端 4 视口 × 5 角色 Playwright UI 几何巡检（0 溢出 / 0 重叠 / 0 运行时错）
python scripts/audit_ui_geometry.py

# 6. 检查后端与数据库就绪状态
curl.exe -s http://127.0.0.1:8000/api/health/ready
```

---

## 8. 给 Cursor 二次开发的硬性约束（请务必遵守）

1. **隐私与脱敏红线**：仓库为公开仓库，**严禁**写入任何真实同学或教职工姓名、学号、联系方式；所有业务与种子数据必须使用虚拟脱敏人名。
2. **禁止绩点字段**：业务需求明确规定系统**不得加入 GPA / 绩点 / 成绩排名**等敏感学业数据，成长档案与评优仅使用活动、考勤、志愿、科研与贡献度维度。
3. **三方 Logo 原色保护**：左上角与欢迎页的「深圳大学」「人工智能学院」「大数据系统计算技术国家工程实验室（BDSC）」三方官方标识**严禁反色、单色化或滤镜改色**，必须保持原始色彩。
4. **角色权限不可混用**：普通学生端**绝不可**出现「班费管理」「资金流水」「通知已读率排行」等管理入口；辅导员约谈督导视图**绝不可**泄露师生一对一谈话私密纪要。
5. **保持数据库内核防线**：不要把原本由 MySQL 触发器/存储过程/CHECK 约束保障的硬规则（如报名上限、超预算 1644 拦截、流水只追加、防自投）降级为纯前端校验。
6. **修改前端必重建**：任何对 `frontend/src/` 的修改，完成后请运行 `cd frontend; npm run build` 更新 `frontend/dist/`，再验证 `http://127.0.0.1:8000`。
7. **修改 SQL 或结构后必跑校验**：修改 `database/*.sql` 后，务必运行 `python scripts/init_database.py --force` 与 `python database/verify_db_integrity.py --skip-import` 确认 `18/18 PASS`；如修改表结构，请同步运行 `python models/generate_pd_models.py` 与 `python models/verify_pd_models.py`。
