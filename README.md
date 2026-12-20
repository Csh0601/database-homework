<div align="center">

# 深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台

**深圳大学 · 人工智能学院 × 大数据系统计算技术国家工程实验室（BDSC） · 2024 / 2025 / 2026 三届 IEEE 荣誉班内部日常事务治理平台**  
*v11.0.0 Production Release · Database-Centric Class Affairs, 23,049-Row Multi-Semester Scale & Concurrent ACID System*

[![Release](https://img.shields.io/badge/Release-v11.0.0_Production-7A0C35?style=for-the-badge)](./README.md)
[![MySQL](https://img.shields.io/badge/MySQL-8.0.40_InnoDB-182F53?style=for-the-badge&logo=mysql&logoColor=white)](./database/)
[![Schema](https://img.shields.io/badge/Schema-24_Tables_%C2%B7_23%2C049_Rows_%C2%B7_46_FKs_%C2%B7_12_Idx-1F6A58?style=for-the-badge)](./database/01_schema_tables.sql)
[![Kernel](https://img.shields.io/badge/Kernel-5_Views_%C2%B7_15_Triggers_%C2%B7_5_Procs_%C2%B7_3_Funcs_%C2%B7_1_Event-8A6A2F?style=for-the-badge)](./database/02_views_triggers_procs.sql)
[![Security](https://img.shields.io/badge/Security-PBKDF2--SHA256_%C2%B7_25%2F25_RBAC_%C2%B7_529_CDC-141C26?style=for-the-badge)](./docs/OPTIMIZATION_15_ROUNDS_V11_REPORT.md)
[![Stack](https://img.shields.io/badge/Stack-FastAPI_%2B_PyMySQL_%C2%B7_Vue_3.5_%2B_Vite_6-182F53?style=for-the-badge)](./frontend/)

[快速一键部署](#2-三种开箱即用一键部署方式) · [演示账号与权限](#3-真实演示账号与三角色权限边界) · [数据库内核全景](#4-数据库内核与性能实测全景v1100) · [仓库目录结构](#5-完整仓库目录结构) · [七大自动化验收](#6-七大自动化验收与压测门禁100-pass) · [交付文档导航](#7-核心学术与工程文档索引)

</div>

---

## 1. 项目概览与核心亮点（`v11.0.0 Production Release`）

本项目是 2026《数据库系统原理课程设计》（**选题 07：班级事务与活动管理平台**）的生产级全栈交付成果，专为 **深圳大学人工智能学院 × 大数据系统计算技术国家工程实验室（BDSC）联合培养的 2024 级（60 人）、2025 级（62 人）、2026 级（49 人）共 171 名真实在籍本科生，以及 58 名真实教职工（1 位专职辅导员 + 4 位班主任 + 53 位学业导师）** 打造。

### 1.1 `v11.0.0` 核心工程突破

- **23,049 行多学期高真实度数据底座（较 v9 增长 `5.74×` / `+474.2%`）**：
  - 严格对齐 **24 张 BCNF 基表 · 257 列 · 46 条物理外键（0 孤儿）· 41 条 `CHECK` 约束 · 12 个复合/覆盖索引**；
  - 100% 真实保留三届 **171 名在籍学生**（含 6 条真实导师异动备注）与 **58 名在编教职工（1 辅导员 + 4 班主任 + 53 学业导师）**，0 敏感学业成绩；
  - 跨 25 个自然月（`2024-09`–`2026-12`）共 `863` 笔资金流水，三届专户实时结余精确守恒 **`7,800.00 / 4,590.00 / 1,760.00` 元**，防篡改 CDC 哈希链扩展至 **`529` 条连续 SHA-256 链**（0 断点）。
- **MySQL 8.0 执行计划深度调优与 15 题高阶 SQL 演练**：
  - 在 `23,049` 行全量库上，21 条核心查询 `EXPLAIN ANALYZE` 实测全部 **`< 3.16 ms`**（中位 `0.1130 ms`，0 慢查询）；
  - 同库 A/B 结构性提速：**`v_mentor_mentee_overview`（`LATERAL + JOIN_ORDER + NO_BNL`）提速 `36.1×`**（峰值 7 人场景 `15.0×`）、**`Q10` 选票统计（`STRAIGHT_JOIN` 小表驱动）提速 `35.0×`**、**`v_award_poll_leaderboard`（条件下推 + 命名窗口 `WINDOW w_poll`）提速 `24.4×`**；
  - 配套 15 题只读高阶 SQL 演练集 [`database/04_advanced_queries_showcase.sql`](./database/04_advanced_queries_showcase.sql)（含 `WITH RECURSIVE`、关系除法 `NOT EXISTS`、`WITH ROLLUP`、`LATERAL`、`JSON_TABLE`、单语句 529 条 CDC 链自检等）。
- **高并发 ACID、热备还原与 25/25 原生 RBAC 安全闭环**：
  - 交付 [`database/05_backup_recovery_and_rbac_demo.sql`](./database/05_backup_recovery_and_rbac_demo.sql) 与 [`scripts/backup_restore_verify.py`](./scripts/backup_restore_verify.py)（`mysqldump --single-transaction` 沙盒热备全量还原对账 + 嵌套 `SAVEPOINT` 灾备回滚 + **25/25 MySQL 原生三角色 RBAC** 授权解析与实连越权拦截）；
  - 28 组核心 API 在 `23,049` 行库下 100% 返回 HTTP `200`，最高中位延迟仅 **`59.82 ms`**；16 线程 ACID 并发抢座/防超票/防重审/混合报退 **5/5 PASS（0 死锁、0 残留）**；`PUT /api/auth/profile` 列级白名单权限闭环（API **39/39 PASS**、RBAC **43/43 PASS**、数据库沙盒 **15/15 PASS**）。
- **5 轮 Fancy UI 精雕、0 静态告警与 236 态真机深测**：
  - 确立 **80/15/5 退饱和深大荔枝红（`#7A0C35`）× 牛津藏蓝（`#182F53`）** 建筑制图美学与物理级动效引擎（`useMotion.js` / `usePrecisionTilt.js` / `useDraftingSpotlight.js`），全站 **0 `transition: all`**、**0 `bounce-easing`**、**6/6 `v-html` XSS 清洗**、`impeccable detect` 返回 **`[]`（0 警告）**；
  - Playwright 自动化脚本 [`scripts/audit_ui_geometry.py`](./scripts/audit_ui_geometry.py) 完成 4 视口 × 5 身份 **236 态 + 12 图海螺磁吸灯箱 + `prefers-reduced-motion`** 无溢出/无遮挡全绿深测。

### 1.2 两项核心系统定位铁律

1. **严格定位于班级内部日常事务治理（与学院对外宣传官网彻底剥离）**
   - 仅服务于三届 IEEE 荣誉班日常内部协同：活动发布与并发防超卖抢报、6 位口令现场签到与公假免签结算、阳光班费收缴与专项预算报销核销、分级必读通知督办、请假销假审批、民主评优无记名投票及班级规章/复盘归档。
2. **100% 零敏感学业成绩隐私保护**
   - 全库 24 表、5 视图、后端接口与前端视图 **不采集、不存储、不展示** 任何真实学生的课程分数、学业排名或加权学分指标；评优推荐与个人档案以非敏感实绩项数 `milestone_count` 与科研实践/竞赛/公共服务记录量化，全仓通过自动化零敏感词扫描。

### 1.3 系统四层技术架构拓扑

```mermaid
flowchart TB
    subgraph UI["前端交互与设计系统层 (Vue 3.5 + Vite 6 + Tree-Shaken ECharts 5 · 5 轮 Fancy UI · impeccable 0 警告)"]
        Portal["WelcomePortalView: 零 401 冷启动 + 12 腔室深大荔园海螺磁吸画廊 + 分角色两步登录与新生学籍激活"]
        Masthead["82px 全宽退饱和深大荔枝红报头 (#7A0C35): 三方原色官方徽标 + 8 项角色专属平铺导航 + 教师三届瞬切 + Ctrl+K"]
        RoleViews["三角色专属工作台与高阶凭证: 24 刻度 SVG 圆环 / 2.5D 拔地天际线 / 3D 微箔通行证 / 6/6 v-html XSS 清洗"]
    end

    subgraph API["FastAPI 六域网关与安全守卫层 (backend/main.py, auth.py, utils.py, services/*, routers/*)"]
        Guard["安全认证与防爆破层: 加盐 PBKDF2-SHA256 透明升级 + LoginRateLimiter (HTTP 429) + HS256 JWT + 三角色 RBAC"]
        Middleware["双中间件栈: SecurityHeadersMiddleware 安全响应头 + ContextVar SQL 追踪与 _db_trace 注入"]
        Routers["6 大业务路由 + 4 核心服务 + PUT /api/auth/profile 列级权限: 28 组核心 API 最高中位延迟 59.82 ms"]
        ErrHandler["DatabaseTriggerError 拦截器: 捕获 MySQL Error 1644 (SQLSTATE '45000') 转为结构化 400 中文拦截响应"]
    end

    subgraph DAL["原生参数化数据访问层 (backend/db.py & backend/services/*)"]
        Pool["线程安全 PyMySQL 连接池 + ACID transaction() 上下文 + 统一锁序防死锁 + Decimal/Datetime 无损序列化"]
        Sniffer["内核对象识别器: 精准标注 VIEW (v_*) / PROCEDURE (sp_*) / FUNCTION (fn_*) / TRIGGER (trg_*)"]
    end

    subgraph DB["MySQL 8.0.40 InnoDB 关系数据库内核层 (class_affairs_db · v11.0.0)"]
        Schema["24 张 BCNF 物理表 (23,049 行 · 257 列 · 46 外键 0 孤儿 · 41 CHECK · 12 复合索引)"]
        ViewsFuncs["5 个显式列名视图 (120 列 · LATERAL+NO_BNL 36.1× & WINDOW w_poll 24.4×) + 3 个存储函数"]
        ProcsEvents["5 个存储过程 (FOR UPDATE 行锁 / 公假免签结算 / 缴费 / 排行 / 过期关停) + 1 个定时事件 (每 5 分钟)"]
        TriggersCDC["15 个触发器 (11 核心防超卖/超票/自投/停用/超预算 + 4 JSON CDC · 529 条连续 SHA-256 链) + 3 类原生 RBAC 角色"]
    end

    Portal & Masthead & RoleViews <-->|"RESTful JSON + Bearer JWT"| Middleware
    Middleware --> Guard --> Routers --> Pool --> Sniffer
    Sniffer <-->|"Parameterized SQL / CALL sp_* / SELECT fn_* / SELECT v_*"| Schema & ViewsFuncs & ProcsEvents & TriggersCDC
    TriggersCDC -.->|"SIGNAL SQLSTATE '45000' (Error 1644)"| ErrHandler
    ErrHandler -.->|"HTTP 400 trigger_blocked: true"| RoleViews
```

---

## 2. 三种开箱即用一键部署方式

> 仓库已内置生产级预编译静态产物 [`frontend/dist/`](./frontend/dist/)，克隆后 **无需安装 Node.js** 即可由 FastAPI 直接挂载提供完整服务；同时提供纯 Python 数据库初始化器 `database/init_database.py`，彻底消除对本机 `mysql` CLI 路径的依赖。

### 方式一 · Docker Compose 一键拉起（推荐 · 全平台零配置）

适合评委、助教与任意已安装 Docker Desktop / Docker Engine 的开发者，一条命令同时拉起 MySQL 8.0.40 数据库（自动导入 24 表 23,049 行全量数据与全部内核对象）与 FastAPI 全栈服务：

```bash
git clone https://github.com/Csh0601/database-homework.git
cd database-homework
docker compose up -d --build
```

- 平台访问地址：`http://127.0.0.1:8000`
- Swagger API 交互文档：`http://127.0.0.1:8000/docs`
- 查看初始化与运行日志：`docker compose logs -f app`
- 停止并清理容器：`docker compose down`（如需连带重置数据卷可追加 `-v`）

### 方式二 · Windows 一键启动（零 `mysql` CLI 依赖 · 无需 Node.js）

确保本机已安装 Python `3.10+` 且 MySQL 8.0 服务正在运行（监听 `127.0.0.1:3306`），任选以下一种方式启动：

- **双击图形化启动**：直接双击仓库根目录 [`start_platform.bat`](./start_platform.bat)
- **PowerShell 一键启动**：
  ```powershell
  git clone https://github.com/Csh0601/database-homework.git
  cd database-homework
  .\start_windows.ps1
  ```

脚本将自动完成 Python 依赖检测、通过纯 Python 脚本 `database/init_database.py` 幂等初始化 `class_affairs_db`（按序执行 `01` → `02` → `03`，**零 `mysql.exe` 依赖**）、托管内置 `frontend/dist/` 并拉起 FastAPI 服务，完成后自动打开 `http://127.0.0.1:8000`。

### 方式三 · Linux / macOS 一键启动

确保本机已安装 Python `3.10+` 且 MySQL 8.0 已启动，在终端执行：

```bash
git clone https://github.com/Csh0601/database-homework.git
cd database-homework
chmod +x start_unix.sh && ./start_unix.sh
```

脚本将自动创建/复用 Python 虚拟环境、安装 `backend/requirements.txt`、通过 `database/init_database.py` 纯 Python 初始化全量 23,049 行数据库并监听 `http://127.0.0.1:8000`。

<details>
<summary><b>展开：环境变量配置（<code>backend/.env</code>）、手动分步初始化与前端源码二次开发指南</b></summary>

#### A. `backend/.env` 配置示例（已被 `.gitignore` 忽略，不会泄露本地凭据）

```ini
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=
DB_NAME=class_affairs_db
DB_CHARSET=utf8mb4

JWT_SECRET_KEY=szu-ieee-honor-class-2026-local-secret
JWT_EXPIRE_HOURS=24
```

#### B. 手动初始化数据库与启动后端

```bash
# 1. 安装 Python 依赖
pip install -r backend/requirements.txt

# 2. 纯 Python 幂等初始化数据库（推荐，零 mysql CLI 依赖，自动执行 01 -> 02 -> 03）
python database/init_database.py

# （可选）若本机已将 mysql 加入 PATH，亦可使用标准客户端单遍导入：
# mysql -h 127.0.0.1 -P 3306 -u root --default-character-set=utf8mb4 < database/01_schema_tables.sql
# mysql -h 127.0.0.1 -P 3306 -u root --default-character-set=utf8mb4 < database/02_views_triggers_procs.sql
# mysql -h 127.0.0.1 -P 3306 -u root --default-character-set=utf8mb4 < database/03_seed_realistic_data.sql

# 3. 启动 FastAPI（自动托管预编译 frontend/dist/）
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

#### C. 前端源码热更新开发与重新构建（仅二次修改前端时需要，Node.js `18+`）

```bash
cd frontend
npm install
npm run dev     # 开发热更新模式：http://127.0.0.1:5173（/api 自动代理至 127.0.0.1:8000）
npm run build   # 编译生产静态产物至 frontend/dist/（零错误零警告）
```

</details>

---

## 3. 真实演示账号与三角色权限边界

系统登录门户（`WelcomePortalView.vue`）区分 **学生登录 / 班委登录 / 教师登录** 三条入口，并通过 `POST /api/auth/login` 签发标准 HS256 JWT（内置 `LoginRateLimiter` 60 秒 8 次失败滑动窗口防爆破 `HTTP 429` 及 `PBKDF2-SHA256` 透明升级）。以下 4 类代表性真实账号均对应真实教务名册，测试密码统一为 **`123456`**：

| 角色定位 | 演示账号（学号 / 工号） | 真实姓名与职务 | 登录密码 | 前端可见模块与核心权限边界 |
| :--- | :--- | :--- | :---: | :--- |
| **普通学生** | `2024150065` | **许明川**（2024 级学生） | `123456` | **个人工作台**（24 刻度 SVG 出勤环 + 学业导师卡片）、**班级活动**（抢报/退报、6 位口令签到、3D 微箔入场券与 `.ics`）、**班费申请**（`StudentFeeApplyWorkspace.vue` SQL 层下推隔离，仅见本人缴费与报销）、**班级通知**（主从分栏签收与阅读进度条）、**请假申请**（冲突提醒与返校销假）、**评优投票**（限额匿名投票，禁止自投）、**公告与总结**（只读）、**个人档案**（本人 5 维档案、3D 荣誉名片与实践证明打印） |
| **班委** | `2024401016` / `2025681126` | **顾景行**（2024 级班长） / **林书瑶**（2025 级班长） | `123456` | 锁定管理本班（`2024 级` 60 人 / `2025 级` 62 人）：**班委工作台**（一键催办抽屉 + 掩码 8 列事务总表）、**活动组织**（增删改查、签到场次、考勤积分一键结算）、**班费管理**（预算编制、收缴批次发起与确认、跨 25 个月现金流趋势与全班流水）、**通知督办**（分级发布与按沧海楼栋催办）、**请假申请**、**评优投票**（发起与参投率监管）、**公告与总结**（1:1 活动复盘归档）、**班级年鉴**（受 SoD 约束，无预算/报销/请假/评优终审权） |
| **专职辅导员（跨三届统筹）** | `T2024001` | **陆承安**（专职辅导员） | `123456` | 跨三届统筹视图：**督导总览**（顶栏瞬切 `2024 级 / 2025 级 / 2026 级` 与三届对比条）、**活动考勤**（只读督导）、**经费审批**（预算与报销终审核销，受 `FOR UPDATE` 防重审与 `45000` 超预算红线保护）、**通知督导**、**请假审批**（全员批复与驳回）、**评优审查**（候选人资格终审）、**公告与总结**（只读）、**班级档案**（跨三届档案穿透） |
| **学业导师（跨三届导学视图）** | `T2024007` | **程砚秋**（学业导师，跨 2024/2025/2026 指导 5 名学生） | `123456` | 登录态自动切换为**跨三届学业导师专属视图**，直连 `LEFT JOIN LATERAL + NO_BNL` 改写后的 `v_mentor_mentee_overview`（较 5 路派生表提速 **`15.0×–36.1×`**），毫秒级聚合其名下跨三届 5 名指导学生的活动出勤、请假待办与未读提醒，并在请假审批与档案模块提供「仅看我指导的学生」专属穿透过滤 |

> 完整三届 171 名学生与 58 名教职工（1 辅导员 + 4 班主任 + 53 学业导师）溯源台账请参阅 [`docs/DATA_SOURCES_AND_PROVENANCE.md`](./docs/DATA_SOURCES_AND_PROVENANCE.md)。

---

## 4. 数据库内核与性能实测全景（`v11.0.0`）

### 4.1 物理模式、内核编程与守恒指标

| 考察维度 | `v11.0.0` 实测指标 | 核心内核对象与工程契约 |
| :--- | :---: | :--- |
| **BCNF 基表与多学期规模** | **24 张基表 · 257 列 · 23,049 行** | 较 v9（`4,014` 行）增长 **`5.74×`（`+474.2%`）**；真实保留 3 届班级、171 学生、58 教职工（1 辅导员 + 4 班主任 + 53 学业导师）、18 班委；扩容至 135 活动、5,349 报名、96 考勤场次、4,168 签到、90 复盘、123 通知、6,467 已读、186 请假、13 班费批次、736 缴费、45 预算、177 报销、863 笔流水、24 评优、150 候选、3,550 选票、90 公告、529 CDC 日志 |
| **参照与域完整性** | **46 条外键（0 孤儿）· 41 `CHECK`** | `student.mentor_teacher_id` 支持 `ON DELETE SET NULL` 兼容导师异动；三届专户跨 25 个月逐笔递推差额 `0.00`，实时结余精确守恒 **`7,800.00 / 4,590.00 / 1,760.00` 元** |
| **复合 / 覆盖索引** | **12 个复合 / 覆盖索引** | 覆盖活动过滤与过期巡检、资金流水分页、待审报销队列、通知置顶排序、请假免签核验、导师导学覆盖扫描、未缴班费筛选与选票聚合 |
| **显式列名视图** | **5 个视图（120 列，零 `SELECT *`）** | `v_mentor_mentee_overview`（`LATERAL + JOIN_ORDER + NO_BNL`）、`v_award_poll_leaderboard`（命名窗口 `WINDOW w_poll` + 条件下推）、`v_class_finance_overview`、`v_activity_checkin_stats`、`v_notice_unread_tracker` |
| **触发器与防篡改 CDC** | **15 个触发器（11 核心 + 4 CDC）** | 覆盖防超卖、已结算禁删、防超预算/透支、流水只追加、防超票、**禁止自投**、**停用账号拦截**及 `FOR UPDATE` 防重审；4 个 CDC 触发器写入 JSON 前后镜像与 **`529` 条连续 SHA-256 哈希链**（`#1` `7c9afb8bd1ac9939...` → `#529` `02c3fc8ecb0b8279...`，0 断点） |
| **过程 / 函数 / 事件 / RBAC** | **5 过程 · 3 函数 · 1 事件 · 3 原生角色** | `sp_register_activity_safe`、`sp_settle_activity_attendance`、`sp_confirm_fee_payment`、`sp_student_engagement_ranking`、`sp_auto_close_expired_activities`；`fn_budget_remaining_quota`、`fn_notice_confirm_rate`、`fn_student_attendance_rate`；`evt_auto_close_expired_activities`（每 5 分钟）；`role_student` / `role_committee` / `role_teacher`（**25/25 原生 RBAC 实连校验通过**） |

### 4.2 同库（`23,049` 行）结构性 SQL A/B 实测与全栈延迟

- **21 条核心查询基准**：全部 `< 3.16 ms`（中位 `0.1130 ms`，最大 `3.1600 ms`，0 报错，0 慢查询）。
- **28 组核心 API 实测**：在 `23,049` 行全量库下 28/28 返回 HTTP `200`，最高中位延迟仅 **`59.82 ms`**。

| 实测编号 | 优化场景 | 优化后方案 vs 对照组 | Optimizer Cost (`B → A`) | 中位耗时 ms (`B → A`) | 实测提速 |
| :---: | :--- | :--- | ---: | ---: | ---: |
| **AB-1** | `v_mentor_mentee_overview`（2 名指导学生） | `LATERAL + JOIN_ORDER(s, ci) + NO_BNL(ci)` vs 5 路全表 `GROUP BY` 派生表 | `72,371.4 → 187.93` | `17.6000 → 0.4880` | **`36.1×`** (-97.2%) |
| **AB-2** | `v_mentor_mentee_overview`（7 名指导学生峰值） | `LATERAL + JOIN_ORDER(s, ci) + NO_BNL(ci)` vs 5 路全表 `GROUP BY` 派生表 | `253,299.1 → 614.30` | `17.5000 → 1.1700` | **`15.0×`** (-93.3%) |
| **AB-3** | `Q10` 评优选票统计（`poll_id=2`） | `award_candidate STRAIGHT_JOIN award_vote` 小表驱动 vs 全扫选票索引 | `1,625.8 → 17.38` | `2.8600 → 0.0816` | **`35.0×`** (-97.1%) |
| **AB-4** | `v_award_poll_leaderboard`（`poll_id=2`） | Derived Condition Pushdown + 命名窗口 `WINDOW w_poll` vs 禁用条件下推 | `3.51 → 3.17` | `1.4200 → 0.0582` | **`24.4×`** (-95.9%) |

---

## 5. 完整仓库目录结构

```text
database-homework/
├── Dockerfile                                    # 生产级多阶段/轻量 FastAPI + 预编译前端容器镜像定义
├── docker-compose.yml                            # MySQL 8.0.40 + FastAPI 全栈一键编排文件
├── start_platform.bat                            # Windows 双击一键启动脚本（零 mysql CLI / 零 Node.js 依赖）
├── start_windows.ps1                             # Windows PowerShell 一键初始化与启动脚本
├── start_unix.sh                                 # Linux / macOS 一键初始化与启动脚本
├── models/                                       # SAP PowerDesigner 16.7 三层规范数据模型
│   ├── IEEE_Class_Affairs_Platform.cdm           # 概念数据模型 (22 实体 + 2 带属性 M:N 关联，0 重叠)
│   ├── IEEE_Class_Affairs_Platform.ldm           # 逻辑数据模型 (24 逻辑实体 + 46 逻辑关系)
│   ├── IEEE_Class_Affairs_Platform.pdm           # 物理数据模型 (24 表 257 列 + 5 视图 120 列 = 29 节点 0 重叠 · 46 外键 · 12 索引)
│   ├── generate_pd_models.py                     # 模型确定性构建脚本
│   └── verify_pd_models.py                       # 模型完整性、零敏感词与画布 0 重叠自动化审计套件
├── database/                                     # MySQL 8.0 核心建库脚本、高阶 SQL 演练、灾备演示与核验套件
│   ├── 01_schema_tables.sql                      # 24 张 BCNF 物理表 (257 列) + 46 外键 + 12 复合索引 + 41 CHECK 约束
│   ├── 02_views_triggers_procs.sql               # 5 视图 (LATERAL+NO_BNL / WINDOW w_poll) + 15 触发器 + 5 过程 + 3 函数 + 1 事件 + 3 RBAC 角色
│   ├── 03_seed_realistic_data.sql                # 三届 171 学生 + 58 教职工 + 23,049 行多学期全非空种子数据（529 条 CDC 链）
│   ├── 04_advanced_queries_showcase.sql          # [v11] 15 题只读高阶 SQL 演练集 (CTE / 递归日历 / 窗口 / LATERAL / JSON_TABLE / CDC 自检)
│   ├── 05_backup_recovery_and_rbac_demo.sql      # [v11] 热备还原说明、嵌套 SAVEPOINT 灾备回滚与 3 类原生 RBAC 权限隔离演示
│   ├── init_database.py                          # [v11] 跨平台纯 Python 数据库一键初始化脚本（零 mysql CLI 依赖）
│   ├── verify_db_integrity.py                    # 数据库导入与 24 表 / 23,049 行 / 529 CDC 链 / 15 项沙盒回滚核验套件
│   ├── migrations/                               # 数据库演进迁移脚本与归档
│   └── snapshots/                                # snapshot_and_rollback.py 生成的全量 SQL 快照与 manifest.json
├── backend/                                      # FastAPI + 原生参数化 PyMySQL 后端服务
│   ├── main.py                                   # 应用入口、SecurityHeadersMiddleware、_db_trace 中间件、45000 拦截与 dist 静态托管
│   ├── db.py                                     # 线程安全 PyMySQL 连接池、环境变量配置与 ACID transaction() 上下文
│   ├── auth.py                                   # 加盐 PBKDF2-SHA256 透明升级、HS256 JWT 签发与三角色 RBAC 守卫
│   ├── utils.py                                  # 10 个公共日期规范化、类型转换、脱敏与鉴权辅助工具
│   ├── requirements.txt                          # Python 依赖清单
│   ├── services/                                 # 核心服务层 (finance_summary / chronicle_service / kernel_audit / rate_limit)
│   └── routers/                                  # 6 大领域路由（含 PUT /api/auth/profile 列级权限，零 SELECT *，单次聚合 CTE）
├── frontend/                                     # Vue 3.5 + Vite 6 + Tree-Shaken ECharts 5 前端工程 (impeccable 0 警告)
│   ├── dist/                                     # [随库交付] 预编译生产静态产物，免安装 Node.js 即可运行
│   ├── public/branding/                          # 深圳大学 / 人工智能学院 / BDSC 国家工程实验室官方原色徽标与 12 张三校区实景图
│   └── src/
│       ├── styles/tokens.css                     # 80/15/5 退饱和深大荔枝红 (#7A0C35) × 牛津藏蓝 (#182F53) 设计令牌 (WCAG AA)
│       ├── styles/design-system.css              # 0px 建筑几何排版、公共基础样式、焦环与 prefers-reduced-motion 降级
│       ├── composables/                          # 物理级动效引擎 (useMotion / usePrecisionTilt / useDraftingSpotlight / useSlidingThumb)
│       ├── views/                                # WelcomePortalView + 8 大业务视图
│       ├── components/                           # 按域模块化组件（含 dashboard/workbench-shared.css 与 6/6 v-html XSS 清洗）
│       └── utils/                                # format.js / brandMeta.js / markdown.js / icsCalendar.js / reminderCopy.js 等
├── scripts/                                      # 数据生成、灾备核验、并发压测、性能基准与 Playwright 几何审计工具
│   ├── generate_v10_seed.py                      # 多学期仿真数据确定性生成器（输出 23,049 行全非空 SQL）
│   ├── backup_restore_verify.py                  # [v11] 双 1 持久化 + mysqldump 沙盒还原 + SAVEPOINT + 25/25 原生 RBAC 套件 (3/3 PASS)
│   ├── audit_ui_geometry.py                      # [v11] Playwright 4 视口 × 5 身份 236 态 + 12 图灯箱 + reduced-motion 几何审计套件
│   ├── verify_rbac_boundaries.py                 # 三角色 × 三年级 API 越权渗透与隐私边界验证套件 (43/43 PASS)
│   ├── verify_api_workflows.py                   # 端到端 CRUD、触发器拦截、529 CDC 链与资料列级权限回归套件 (39/39 PASS, 0 残留)
│   ├── verify_concurrency_acid.py                # 16 线程 ACID 并发抢报/防超票/防重审/零死锁与零污染压测套件 (5/5 PASS)
│   ├── benchmark_explain_v9.py                   # MySQL 8.0 EXPLAIN ANALYZE 21 查询与 4 组同库 A/B 性能基准脚本 (21/21 PASS)
│   └── snapshot_and_rollback.py                  # Git Tag + MySQL 全量快照备份与回退 CLI
└── docs/                                         # 学术报告、性能基准、设计规范与演进总账
    ├── OPTIMIZATION_15_ROUNDS_V11_REPORT.md      # [v11] v11.0.0 15 轮全栈精修、23,049 行扩容、Fancy UI 与 236 态深测总报告
    ├── DB_QUERY_PERFORMANCE_REPORT.md            # MySQL 8.0 23,049 行全量库 EXPLAIN ANALYZE 21 查询与 A/B 提速报告
    ├── DATA_SOURCES_AND_PROVENANCE.md            # 三届 171 名学生、58 位教职工与 23,049 行字段溯源台账
    ├── UI_DESIGN_SPEC.md                         # v11.0.0 退饱和深大荔枝红 × 牛津藏蓝 UI 与动效设计规范
    ├── 数据库课程设计报告_IEEE班级事务与活动管理平台.md
    ├── PowerDesigner操作与截图导出保姆级指南.md
    ├── 5分钟系统展示视频_分镜脚本与逐字演讲稿.md
    ├── OPTIMIZATION_20_ROUNDS_V10_POLISH_REPORT.md
    ├── OPTIMIZATION_DAY2_15_ROUNDS_V9_REPORT.md
    ├── OPTIMIZATION_20_ROUNDS_REPORT.md
    └── NIGHTLY_EVOLUTION_LOG.md
```

---

## 6. 七大自动化验收与压测门禁（100% PASS）

克隆仓库并启动数据库/后端服务后，可依次运行以下 **7 套独立自动化核验与基准脚本**（外加 Playwright 前端实机几何审计）完成端到端复验：

```bash
# 门禁 1：数据库全链路导入、24 表 (23,049 行 / 257 列) / 46 FK / 12 索引 / 5 视图 / 15 触发器 / 5 过程 / 3 函数 / 1 事件 / 529 CDC 链 + 15 项沙盒回滚核验 [15/15 PASS]
# （若已初始化数据库，可追加 --skip-import 直接核验当前库）
python database/verify_db_integrity.py

# 门禁 2：SAP PowerDesigner 16.7 三层模型（CDM / LDM / PDM 29 节点）跨层一致性、0 重叠布局与零敏感词核验 [PASS]
python models/verify_pd_models.py

# 门禁 3：双 1 持久化、mysqldump 沙盒热备全量还原对账、SAVEPOINT 灾备回滚与 25/25 MySQL 原生三角色 RBAC 实连校验 [3/3 PASS, 25/25 RBAC]
python scripts/backup_restore_verify.py

# 门禁 4 ~ 6 需先确保 FastAPI 服务已监听 http://127.0.0.1:8000
# 门禁 4：3 角色 × 3 年级 API 越权渗透、安全响应头与学生端隐私隔离边界只读核验 [43/43 PASS]
python scripts/verify_rbac_boundaries.py --base-url http://127.0.0.1:8000

# 门禁 5：学籍注册、PBKDF2 登录、429 限流、全链路 CRUD、45000 拦截、529 CDC 链、三届结余与 PUT /api/auth/profile 列级权限回归 [39/39 PASS, 0 残留]
python scripts/verify_api_workflows.py --base-url http://127.0.0.1:8000

# 门禁 6：16 线程最后 1 席抢报、6 线程防超票、8 线程防重审、12 线程报/退混合零死锁与压测零污染压测 [5/5 PASS, 0 死锁]
python scripts/verify_concurrency_acid.py --base-url http://127.0.0.1:8000

# 门禁 7：MySQL 8.0 EXPLAIN FORMAT=JSON + EXPLAIN ANALYZE 21 查询全 < 3.16 ms 与 4 组同库 A/B 提速基准 [21/21 PASS]
python scripts/benchmark_explain_v9.py

# （可选）前端实机几何审计：Playwright 4 视口 × 5 身份 236 态 + 12 图灯箱 + prefers-reduced-motion 零溢出深测 [236/236 PASS]
python scripts/audit_ui_geometry.py
```

---

## 7. 核心学术与工程文档索引

| 文档 | 核心内容与用途 |
| :--- | :--- |
| 🎯 **[《`v11.0.0` 15 轮全栈精修总报告（v10.0.0 → v11.0.0）》](./docs/OPTIMIZATION_15_ROUNDS_V11_REPORT.md)** | 23,049 行多学期扩容、A/B 提速 `36.1×`、15 题高阶 SQL、热备与 25/25 原生 RBAC、5 轮 Fancy UI 与 236 态真机深测总账 |
| ⚡ **[《MySQL 8.0 EXPLAIN ANALYZE 21 条查询性能基准报告》](./docs/DB_QUERY_PERFORMANCE_REPORT.md)** | 23,049 行全量库上 21 条核心查询执行计划（全 `< 3.16 ms`）与 4 组同库 A/B 结构性提速对比 |
| 📘 **[《数据库课程设计报告 — IEEE 班级事务与活动管理平台》](./docs/数据库课程设计报告_IEEE班级事务与活动管理平台.md)** | 完整五章课程设计学术报告（需求分析、CDM/LDM/PDM 建模、BCNF 证明、24 表数据字典、内核编程与系统验证） |
| 📊 **[《数据来源与字段溯源台账（Data Sources & Provenance）》](./docs/DATA_SOURCES_AND_PROVENANCE.md)** | 三届 171 名在籍学生、58 位教职工（1 辅导员 + 4 班主任 + 53 学业导师）与 23,049 行 24 表字段溯源与零敏感隐私说明 |
| 🎨 **[《UI 视觉与交互设计规范（UI Design Spec · v11.0.0）》](./docs/UI_DESIGN_SPEC.md)** | 80/15/5 退饱和深大荔枝红 × 牛津藏蓝设计令牌、物理级动效引擎、三方原色徽标、零裁切响应式报头与三角色隔离矩阵 |
| 🛠️ **[《PowerDesigner 16.7 操作与截图导出保姆级指南》](./docs/PowerDesigner操作与截图导出保姆级指南.md)** | CDM / LDM / PDM（29 节点 0 重叠）模型审阅与高分辨率矢量导出步骤 |
| 🎬 **[《5 分钟系统展示视频 — 分镜脚本与逐字演讲稿》](./docs/5分钟系统展示视频_分镜脚本与逐字演讲稿.md)** | 课程答辩现场演示节奏、核心数据库内核亮点串联与逐字讲稿 |
| 📜 **历史演进档案** | [`v10.0.0` 20 轮精修总报告](./docs/OPTIMIZATION_20_ROUNDS_V10_POLISH_REPORT.md) · [`v9.0.0` 15 轮优化总账](./docs/OPTIMIZATION_DAY2_15_ROUNDS_V9_REPORT.md) · [`v8.0.0` 20 轮优化台账](./docs/OPTIMIZATION_20_ROUNDS_REPORT.md) · [演进里程碑日志](./docs/NIGHTLY_EVOLUTION_LOG.md) |
