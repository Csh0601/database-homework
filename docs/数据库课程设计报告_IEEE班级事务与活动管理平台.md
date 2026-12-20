# 数据库系统原理课程设计报告

## 《深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台》数据库设计与全栈内核实现

| 项目元数据项 | 详细规格说明 |
| :--- | :--- |
| **课程设计主题** | 2026 数据库课程设计 · 实验 04（深圳大学 IEEE 荣誉班班级治理系统） |
| **选定题目编号** | **选题 07 · IEEE 班级事务与活动管理平台（B 类 · 生活与班级治理类）** |
| **目标服务对象** | **深圳大学 · 人工智能学院 × 大数据系统计算技术国家工程实验室（BDSC） · 人工智能（IEEE荣誉班）2024 级（60 人）+ 2025 级（62 人）+ 2026 级（49 人）共 171 名真实在籍本科生、58 名真实教职工（1 名专职辅导员 + 4 名班主任 + 53 名学业导师）** |
| **系统定位边界** | **班级内部日常事务与活动管理平台**（与学院对外新闻宣传官网严格区分，采用零敏感学业成绩与分数排名隐私保护设计） |
| **系统工程代号** | **SZU AI · IEEE Governance Nexus（`SZU AI · IEEE HONORS` · `v11.0.0`）** |
| **数据库管理系统** | **MySQL 8.0.40**（存储引擎 `InnoDB`，字符集 `utf8mb4`，排序规则 `utf8mb4_0900_ai_ci`，库名 `class_affairs_db`） |
| **数据建模工具** | **SAP PowerDesigner 16.7**（全链路交付 `.cdm` 概念模型 $\to$ `.ldm` 逻辑模型 $\to$ `.pdm` 物理模型） |
| **模型规模指标** | **22 个概念实体（21 核心业务实体 + 1 CDC 审计链实体） + 2 个带属性 Merise 多对多关联 = 24 张 BCNF 物理表（257 列，23,049 行全非空，较 v9 增长 `+474.2%` / `5.74×`，46 条外键 0 孤儿记录，41 条 CHECK 约束）** |
| **数据库内核对象** | **5 个显式列名透视视图（共 120 列，含 `LATERAL + NO_BNL` 改写的 `v_mentor_mentee_overview`、`LATERAL` 改写的 `v_class_fund_transparency` 与命名窗口 `WINDOW w_poll` 改写的 `v_award_poll_leaderboard`） + 12 个高频复合/覆盖索引 + 6 组共 15 个触发器（11 业务风控与归档保护 + 4 JSON CDC 哈希链审计，529 条连续链） + 5 个存储过程 + 3 个存储函数 + 1 个定时调度事件（`evt_auto_close_expired_activities`，`event_scheduler=ON`） + 3 类原生 RBAC 列级安全角色** |
| **应用系统技术栈** | 后端 **Python FastAPI + PyMySQL 原生内核访问层**（14,186 行，零 `SELECT *`，内置 Swagger `/docs` 内核实证接口）；前端 **Vue 3.5 + Vite 6 + ECharts 5**（生产级统一身份认证、四身份专属工作台、`CommandPalette` 跨表检索，`SZU Wine #7A0C35 × Oxford Slate Navy #182F53` 克制学术美学，`impeccable` 0 警告） |

---

### 摘 要

高校拔尖创新人才培养实验班——以 **深圳大学人工智能学院 × 大数据系统计算技术国家工程实验室（BDSC）联合培养的 2024 级（`IEEE202401`，60 人）、2025 级（`IEEE202501`，62 人）、2026 级（`IEEE202601`，49 人）三届人工智能（IEEE荣誉班）共 171 名真实在籍本科生与 58 名真实教职工（1 名专职辅导员、4 名班主任、53 名学业导师）** 为服务对象——在班级内部日常治理中普遍面临**高密度名企研学与导师论坛名额稀缺易超卖、三届阳光班费与专项预算报销多头记账易失真、紧急督办通知漏读率高且学科竞赛公假与活动考勤脱节、以及民主评优防刷票与学生学业隐私保护难兼顾**等突出痛点。传统的微信群接龙与离线共享表格缺乏事务隔离性、引用完整性与职责分离控制，极易引发并发报名超额、超预算违规核销与账实不符等一致性事故。

针对上述问题，本文严格遵循数据库系统工程生命周期方法论，基于 **SAP PowerDesigner 16.7** 与 **MySQL 8.0.40（InnoDB / `class_affairs_db`）** 设计并实现了 **《深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台》（IEEE Governance Nexus，v11.0.0）**。平台明确界定为**班级内部日常事务与活动管理工作台**，从底层模式设计上**全面剔除敏感个人课程分数与学业成绩排名数据**，评优候选人采用 **`milestone_count`**（代表性科研竞赛与班务服务实绩项数）替代传统分数指标，并在 `student` 表建立 `fk_student_mentor` 外键与 `mentor_remark` 字段完整映射三届 171 名学子与专职辅导员 **`陆承安`**（`T2024001`）、4 名班主任及 53 名国家工程实验室/人工智能学院真实学业导师的双选及异动归档关系。在概念与逻辑设计阶段，提炼出 **22 个概念实体（21 个核心业务实体 + 1 个防篡改 JSON CDC 审计链实体 `sys_audit_change_log`）**、**3 组带主导端（Dominant Role）的一对一联系**、**39 条一对多联系**及 **2 组带自身属性的 Merise 多对多关联**，规范转换为 **24 个关系模式（257 列、23,049 行跨多学期确定性仿真全非空记录，较 v9 的 4,014 行增长 `+474.2%` / `5.74×`，46 条物理外键 0 孤儿记录、41 条 CHECK 约束）**，经严密函数依赖推导证明全部达到 **BCNF** 范式，且三层 PowerDesigner 模型画布 **100% 零重叠、跨层 100% 对齐**。在物理与内核编程阶段，将 `student`/`teacher` 的 `password_hash` 升级为 `VARCHAR(255)`（支持 PBKDF2-SHA256 加盐迭代哈希并兼容种子迁移），构建了 **12 个高频复合/覆盖 B+Tree 索引**、**5 个显式列名安全透视视图（共 120 列，其中 `v_mentor_mentee_overview` 引入 `LEFT JOIN LATERAL + JOIN_ORDER(s, ci) + NO_BNL(ci)` 使同库单导师查询提速 `36.1×`、7 人峰值提速 `15.0×`；`v_award_poll_leaderboard` 依托条件下推与命名窗口 `WINDOW w_poll` 提速 `24.4×`）**、**6 组共 15 个触发器（涵盖活动直插 `FOR UPDATE` 锁、停用账号全路径 1644 拦截、候选人自投 1644 拦截、已结算活动归档保护、报销三重风控与并发防重审及 4 个 `AFTER UPDATE` JSON CDC SHA-256 哈希链触发器，累计 529 条连续无断点审计链，三届专户精确守恒 `7,800.00 / 4,590.00 / 1,760.00` 元）**、**5 个存储过程**、**3 个存储函数**、**1 个定时调度事件（`event_scheduler=ON`）**、**3 类原生 MySQL 8.0 RBAC 列级授权角色**，并配套交付 **`04_advanced_queries_showcase.sql`（15 题 / 23 条高阶只读 SQL）** 与 **`05_backup_recovery_and_rbac_demo.sql`（双 1 持久化、`mysqldump` 一致性热备、Binlog PITR、嵌套 `SAVEPOINT` 灾备回滚与原生 RBAC 账号绑定）**。应用层采用 **FastAPI（零 `SELECT *`、单次聚合 CTE 与学生隐私 SQL 下推）+ Vue 3（SZU Wine `#7A0C35` × Oxford Slate Navy `#182F53`）** 实现生产级统一身份登录、四身份专属工作台、`CommandPalette` 跨表检索及原生可信验真弹窗，并通过 **15/15 沙盒回滚测试、23,049 行规模下 21 条 `EXPLAIN ANALYZE` 基准（全部 `< 3.16 ms`，中位 `0.113 ms`）、16 线程 ACID 并发零死锁压测（`5/5 PASS`，`522.4 ms`）、`43/43` RBAC 边界核验、`39/39` 全链路 API 回归（含 `PUT /api/auth/profile`）与 `3/3` 备份还原自动化验收（`3,626 KB` 真实热备沙盒还原 + `25/25` 原生 RBAC）**，充分验证了关系数据库内核在高可靠班级治理风控中的核心基石价值。

**关键词**：数据库课程设计；PowerDesigner 三层建模；BCNF 范式证明；零敏感学业隐私设计；`LEFT JOIN LATERAL` 视图优化；悲观排他行锁；触发器强约束；JSON CDC 哈希链；RBAC 列级授权；备份与灾备恢复

### Abstract

Honors engineering cohorts require rigorous internal governance across scarce seminar quotas, multi-term class fund budgets, mandatory compliance notices, leave-linked attendance, and fair peer recognition. Serving **171 undergraduate students** (2024, 2025, and 2026 cohorts: 60, 62, and 49 students) and **58 faculty members** (1 full-time counselor, 4 head teachers, and 53 academic advisors) from the **College of Artificial Intelligence, Shenzhen University**, in collaboration with the **National Engineering Laboratory for Big Data System Computing Technology (BDSC)**, this project designs and implements the **SZU AI · IEEE Honors Class Affairs and Activities Management Platform (`IEEE Governance Nexus`, `v11.0.0`)** on **SAP PowerDesigner 16.7** and **MySQL 8.0.40 (`InnoDB`, `utf8mb4`, `class_affairs_db`)**.

Following a database-centric governance architecture, the schema enforces a strict privacy boundary that excludes all sensitive course scores and academic rankings, representing candidate achievements via `milestone_count` while mapping advisor-mentee relationships through `fk_student_mentor`. From conceptual to physical modeling, **22 conceptual entities** and **2 Merise many-to-many associations with attributes** are normalized into **24 BCNF base tables** (`257` columns, `23,049` deterministic multi-term rows—`+474.2%` / `5.74×` over the `v9.0` baseline—`46` foreign keys with zero orphans, and `41` `CHECK` constraints) with zero canvas overlap across `.cdm`, `.ldm`, and `.pdm`. At the database kernel layer, the platform implements **12 composite/covering indexes**, **5 explicit-column views** (`120` columns; `LEFT JOIN LATERAL + JOIN_ORDER/NO_BNL` achieves `36.1×` and `15.0×` A/B speedups on `v_mentor_mentee_overview`, `STRAIGHT_JOIN` achieves `35.0×` on vote aggregation, and Derived Condition Pushdown with named `WINDOW w_poll` achieves `24.4×` on `v_award_poll_leaderboard`), **15 triggers** (covering row-locked anti-overselling, suspended-account and self-voting `1644` blocks, triple-guard reimbursement verification, append-only ledger immutability, and a `529`-entry tamper-evident SHA-256 JSON CDC chain), **5 stored procedures**, **3 stored functions**, **1 scheduled event** (`event_scheduler=ON`), **3 column-level RBAC roles**, and complete **backup, nested `SAVEPOINT` rollback, and PITR disaster-recovery workflows**. Built with **FastAPI + native PyMySQL** and **Vue 3**, the full-stack system passes all six automated verification gates (`15/15` sandbox integrity, `21/21` `EXPLAIN ANALYZE` queries `< 3.16 ms` with `0.113 ms` median, `5/5` 16-thread ACID zero-deadlock stress tests in `522.4 ms`, `43/43` RBAC checks, `39/39` end-to-end API workflows, and `3/3` live `mysqldump` `3,626 KB` sandbox restore tests with `25/25` native RBAC checks).

**Keywords**: Database Design; PowerDesigner CDM/LDM/PDM; BCNF Normalization; Privacy-Preserving Schema; `LEFT JOIN LATERAL`; Row-Level Locking; Triggers & JSON CDC Hash Chain; Column-Level RBAC; Backup and Recovery

---

## 第 1 章 课题背景与需求分析

### 1.1 课题背景与研究意义

深圳大学人工智能（IEEE荣誉班）（官方简称“深大 i 班”）隶属 **深圳大学人工智能学院**，依托 **大数据系统计算技术国家工程实验室（BDSC）** 协同培养拔尖创新本科人才，目前在籍涵盖 **2024 级（`IEEE202401`，60 人）、2025 级（`IEEE202501`，62 人）与 2026 级（`IEEE202601`，49 人）共 171 名本科生**，并配备 **1 名专职辅导员（`陆承安`）、4 名班主任与 53 名院内及国家工程实验室真实学业导师（共 58 名真实教职工）**。在班级日常运行中，荣誉班呈现出“高密度导师论坛与名企移动课堂参访、高频次学科竞赛外出公假、多届别阳光班费与专项预算双签共管、以及合规民主评优”四大特征。需要特别指出的是，**本平台严格定位于班级内部日常事务与活动管理工作台**，与面向外部访客的学院新闻宣传官网严格区分，并严守**零敏感学业成绩与分数排名隐私边界**。

在缺乏专业关系数据库支撑的传统班务模式下，班级长期依赖即时通讯群接龙与手工 Excel 台账，暴露出四大亟待解决的数据管理痛点：

1. **稀缺名额并发抢报中的“超卖”与过期状态滞后痛点**：班级定期组织南山高新园校友工位走访（限 15 人）、腾讯滨海大厦/华为坂田基地移动课堂、粤海校区汇智楼研讨室专业书漂流角（限 8 人）等小规模活动。传统问卷工具在并发抢报或“退报补录”时缺乏行级排他锁与原子计数联动，极易出现超额报名或活动已结束后状态长期滞留 `OPEN` 的问题。
2. **三届阳光班费收支与专项预算审批中的“账实脱节”与“超支失控”痛点**：2024–2026 三届荣誉班分别建有独立阳光班费专户，涉及学期统一收缴、学风建设资料费、大巴协议租赁与文体采购等多笔资金往来。手工记账无法在审批瞬间强制校验 **“报销金额 $\le$ 专项预算剩余可用额度”** 与 **“报销金额 $\le$ 班费总账实时可用余额”** 双重红线，也无法防范事后篡改历史流水。
3. **分级通知必读督办与“请假—考勤—积分”多模块割裂痛点**：期末考风考纪、致真楼 1015《导师论坛》常态化考勤、智算中心算力券申领等重要通知在群聊中极易被刷屏淹没；同时，学子因参加 AIC 全国总决赛答辩、跨校区实验联调或前往深圳大学总医院就诊办理请假后，传统考勤打卡与请假审批彼此孤立，导致已获批请假同学在考勤结算时被误记缺勤。
4. **民主评优差额选举中的隐私保护与防刷票痛点**：荣誉班评优推选需在**不收集、不暴露任何敏感个人分数或学业成绩排名**的前提下，依据代表性科研竞赛与班务实绩项数（`milestone_count`）、第二课堂素拓积分与民主投票完成差额推选，同时兼顾候选人资格审查（`QUALIFIED`）、单人单次投票唯一性、单名学生累计投票上限以及前端无记名凭证核验。

因此，本课题严格践行 **“数据模型先行，核心约束下沉内核（Database-Centric Governance）”** 的工程哲学，将并发防超卖锁控、过期活动定时自动关停、三重财务风控拦截、只追加审计流水、公假自动免签结算、JSON CDC 哈希链存证及三角色列级职责分离深度固化于 **MySQL 8.0 数据库内核层**。

---

### 1.2 三类法定用户角色权限分析

依据课程设计选题 07 规范及深圳大学人工智能（IEEE荣誉班）真实组织架构，系统严格划分 **班委管理员（`COMMITTEE`）**、**本班普通学生（`STUDENT`）** 与 **指导教师/专职辅导员（`TEACHER`）** 三类法定用户角色，在三届共 171 名在籍学子与 58 位教师中构建了严守 **职责分离原则（Segregation of Duties, SoD）** 的权限体系：

```mermaid
flowchart TB
    subgraph Users["SZU AI · IEEE 荣誉班三届法定用户体系 (171 名真实在籍学生 + 58 位真实教师)"]
        direction LR
        C["班委管理员 COMMITTEE (三届共18人) · 如2024级班长顾景行 / 生活委员沈嘉言 / 学习委员贺清扬 / 2025级班长林书瑶等"]
        S["本班学生 STUDENT (三届171人全集) · 如普通学生代表许明川 (2024150065, 导师程砚秋)"]
        T["指导教师与辅导员 TEACHER (58人) · 专职辅导员陆承安 (T2024001) + 4位班主任 + 53位学业导师"]
    end

    subgraph KernelRBAC["MySQL 8.0 内核 RBAC 角色映射与继承拓扑"]
        direction LR
        RC["role_committee (班务组织、活动CRUD与对账角色)"]
        RS["role_student (基础自助与阳光监督角色)"]
        RT["role_teacher (跨三届督导与四项核心审批角色)"]
        RS -->|"GRANT role_student TO role_committee (角色继承)"| RC
    end

    C --> RC
    S --> RS
    T --> RT
```

1. **班委管理员（`COMMITTEE` $\leftrightarrow$ 数据库角色 `role_committee`）**：
   - **人员构成与精细分工**：由 2024、2025、2026 三届班级民主选举产生的每班 6 名（共 18 名）在任学生干部组成，通过 `committee_member.perm_scope` 细分业务职权——以 2024 级为例，包括 **班长·顾景行**（学号 `2024401016`，`ALL` 统筹全权，导师林启明）、**团支书·温舒然**（`2024401015`，`ALL`）、**生活委员·沈嘉言**（`2024012007`，`FINANCE` 财务专管，导师韩修远）、**学习委员·贺清扬**（`2024401027`，`ACADEMIC` 学风科创，导师韩修远）、**文体委员·唐叙白**（`2024401035`，`ACTIVITY`）与 **宣传委员·郑浩洋**（`2024401020`，`PUBLICITY`）；2025 级由 **班长·林书瑶**（`2025681126`）、生活委员 **董瑞阳** 等 6 人组成；2026 级由 **班长·范柏森**（`2026681134`）、生活委员 **丁浩恒** 等 6 人组成。
   - **双重身份特性与权限边界**：班委本质上首先是本班在籍学生（`committee_member` 与 `student` 呈 1:1 关联），因此 `role_committee` 完整继承 `role_student` 的个人活动参与、签到与投票权利；在此之上扩展了**班级活动完整 CRUD（发布、编辑、结束/取消、删除未结算草稿）、开启 6 位口令签到场次并一键结算考勤与积分、编制专项预算、发起班费收缴批次并核验入账、发布分级通知并穿透查看未读督办名单、发起评优投票项目、撰写 1:1 活动复盘总结与发布公告喜报**的管理权限。**但受 SoD 原则严格限制，班委无权自行审批自己编制的专项预算，亦无权终审批准任何班费报销单或学生请假单。**

2. **本班普通学生（`STUDENT` $\leftrightarrow$ 数据库角色 `role_student`）**：
   - **人员构成**：三届 IEEE 荣誉班全体 **171 名真实在籍本科生**（典型代表如 2024 级 **许明川**，学号 `2024150065`，学业导师：程砚秋），并支持新生通过 **`POST /api/auth/register`** 自助注册建档并同步更新班级在籍人数。
   - **核心权限边界**：享有充分的自助业务办理权与适度隐私保护——前端进入严格的**学生专属视图（`个人工作台` + `班费申请` 等）**，支持**浏览活动并高并发抢报/退报、输入 6 位口令签到、查看本人待缴班费并作为经办人提交报销申请（学生隐私过滤条件直接下推至 SQL 层，隔离全班财务总账与预算明细）、阅读通知并提交必读确认回执、提交病/事/竞赛公假并在返校后打卡销假、在零敏感学业成绩约束下申报实绩项并参与无记名限额投票、阅览公告与活动总结、个人档案导出以及通过 `PUT /api/auth/profile` 自助更新本人手机号、邮箱与头像主题色**。数据库列级授权严禁学生读取他人 `password_hash` 或篡改任何审批状态列、积分列与账本流水。

3. **指导教师与专职辅导员（`TEACHER` $\leftrightarrow$ 数据库角色 `role_teacher`）**：
   - **人员构成**：由 **1 名专职辅导员 `陆承安`**（工号 `T2024001`，`COUNSELOR`，驻沧海校区致真楼 1002 学生工作办公室，统筹三届思政安全督办与日常审批）、**4 名班主任**（`HEAD_TEACHER`：**方致远** `T2016001`、**宋景明** `T2024002`、**韩修远** `T2024003`、**苏婉清** `T2024038`）及 **53 名真实学业导师**（`ACADEMIC_ADVISOR`，含 **程砚秋**、**廖清和**、**赖致和**、**程嘉禾**、**熊润之** 等，合计 **58 名真实教职工**）组成。
   - **核心权限边界**：具备 **2024 / 2025 / 2026 三届一键切换督导总览**及“我的学业导师名下学子（`is_my_mentee`）”精准跟进视图，对活动考勤与公告总结坚持**只读督导**（绝不越权显示班委操作按钮），并**独占四大关键业务流的数据库列级审批权（Exclusive Approval Privileges）**：① 专项班费预算审批（`fund_budget.approval_status`）；② 班费支出报销单终审核销（`expense_claim.audit_status`）；③ 学生请假单批复（`leave_request.approval_status`）；④ 评优候选人参评资格审查（`award_candidate.qualify_status`），同时可直接发布紧急督办通知。

表 1-1 汇总了三类法定用户在七大核心业务模块中的界面隔离与权限矩阵：

| 功能模块编号与名称 | 班委管理员 (`COMMITTEE`) | 本班学生 (`STUDENT`) | 指导教师 (`TEACHER`) | 数据库层核心约束与安全机制 |
| :--- | :--- | :--- | :--- | :--- |
| **01 活动发布与报名上限** | **活动组织**：活动全 CRUD、编辑重算状态、删未结算草稿 | **班级活动**：浏览活动、并发抢报、截止前取消退报 | **活动考勤**：跨三届只读督导活动开展与满员率 | `sp_register_activity_safe` (`FOR UPDATE`) + `trg_before_activity_delete` + `sp_auto_close_expired_activities` |
| **02 口令签到与考勤结算** | 开启 6 位口令签到场次、一键结算考勤与积分 | 有效期内输入 6 位口令自助打卡签到 | 只读审阅各场活动出勤率与缺勤/请假明细 | `sp_settle_activity_attendance` 自动识别获批请假单补录 `LEAVE` 免签 |
| **03 阳光班费与预算报销** | **班费管理**：编制预算、发起收缴批次、确认缴费入账 | **班费申请**：查看本人待缴批次、发起报销申请单 | **经费审批**：**审批专项预算、终审批准/驳回报销申请单** | `trg_before/after_expense_claim_approve` 三重拦截 + `fn_budget_remaining_quota` + 只追加流水 |
| **04 分级通知与必读督办** | **通知督办**：发布分级/置顶通知、穿透未读名单 | **班级通知**：阅览通知、一键提交必读确认回执 | **通知督导**：直接发布重要通知、查看确认率 | `v_notice_unread_tracker` 反半连接视图 + `fn_notice_confirm_rate` + `(notice_id, student_id)` 主键 |
| **05 请假审批与销假闭环** | 考勤结算时自动联动读取获批关联活动请假状态 | 提交病/事/竞赛公假申请单、返校打卡销假 | **请假审批**：**批准/驳回请假单并签署批注意见** | 列级 `GRANT` 隔离申请列与审批列 + 时间先后 `CHECK` 约束 + CDC 审计链 |
| **06 评优申报与限额投票** | 创建差额评优投票项目、配置名额与单人票数上限 | 提交 `milestone_count` 实绩申报、无记名限额投票 | **评优审查**：**审查候选人资格 (`QUALIFIED`/`REJECTED`)** | `trg_before/after_award_vote_insert` 防刷票 + `v_award_poll_leaderboard` 命名窗口排名（零敏感成绩） |
| **07 公告与活动总结中心** | 撰写 1:1 活动复盘决算总结、发布/编辑班规喜报公告 | 阅览班级规章制度、竞赛荣誉喜报与 1:1 活动总结 | 只读督导审阅班级建设成果、公告与活动复盘归档 | `activity_summary.activity_id` 唯一外键保证 1:1 归档完整性 |

---

### 1.3 七大核心业务功能模块需求详述

围绕选题 07 规定的全部基本功能与核心建模点，结合深圳大学人工智能（IEEE荣誉班）三届真实运行场景，系统细化出以下七大核心功能模块需求：

#### （1）模块 01：第二课堂活动全生命周期管理与报名上限严控
- **多维分类与完整 CRUD 编排**：支持按“学术科创与名企参访”、“学业帮扶与实训”、“党团主题实践”、“文体联谊与身心成长”、“班级大会与导师论坛”等字典分类（`activity_category`）发布活动，支持活动编辑（`PUT /api/activities/{id}`，修改人数上限时自动重算 `OPEN`/`FULL` 状态）、手动结束/取消（`PATCH /api/activities/{id}/status`）及安全删除未结算草稿（`DELETE /api/activities/{id}`，已结算活动由 `trg_before_activity_delete` 硬拦截）。
- **并发防超卖与过期自动关闭**：学生报名时原子校验开放状态、截止时间与名额上限；抢占最后一席自动跃迁 `FULL`，取消退报自动减 1 并由 `FULL` 恢复 `OPEN`。同时借助复合索引 `idx_activity_status_endtime`、存储过程 `sp_auto_close_expired_activities` 及每 5 分钟运行的定时事件 `evt_auto_close_expired_activities`，自动将过期开放/满员活动归档为 `ENDED`。

#### （2）模块 02：现场口令签到与请假联动免签结算
- **限时口令场次管理**：组织班委针对具体活动开启签到场次（`checkin_session`），生成 6 位数字核验口令码（如 `882026`）并设定有效时间窗（`valid_from` 至 `valid_until`）。学生在有效期内输入正确口令完成签到打卡（记录 `PRESENT` 或 `LATE`）。
- **智能考勤请假联动结算**：签到截止后，班委执行“一键考勤与积分结算”。数据库内核自动扫描全体有效报名学生：① 已打卡者按出席状态发放积分（`PRESENT` 全额、`LATE` 半额）；② 未现场打卡但在 `leave_request` 表中持有针对本活动且已获批准（`APPROVED` 或 `REPORTED_BACK`）请假单的同学，系统**自动补录 `LEAVE` 免签记录并备注关联请假单号**；③ 其余未打卡且无获批请假单者自动记为 `ABSENT`，最终将场次锁死为 `SETTLED`、活动归档为 `ENDED`。

#### （3）模块 03：三届阳光班费总账、统一收缴与专项预算报销闭环
- **一班一专户与恒等式治理**：2024、2025、2026 三届荣誉班分别设立独立阳光班费专户（`class_fund_account`），实时维护 `current_balance`、`total_income`、`total_expense` 及低水位预警线（`warning_threshold`）。
- **统一收缴批次与实名回执**：生活委员发起学期班费收缴批次（`fee_collection_batch`），自动生成对应班级应缴明细（`fee_payment`）。每确认一名同学缴费到账，系统在单事务内同步更新个人回执状态、批次已缴人数、总账余额与总收入，并写入 `INCOME` 审计流水。
- **“无预算不支出、超额度必拦截”报销核销**：班委预先编制专项预算（`fund_budget`）报请指导教师审批；内置存储函数 `fn_budget_remaining_quota(budget_id)` 实时核算预算剩余可用额度。学生采购后凭正规 20 位电子发票号与商户名称提交挂靠预算的报销申请单（`expense_claim`）。教师终审批准瞬间，内核触发器强制校验：**① 关联预算必须已获批；② 预算已用额 + 本次报销额 $\le$ 核定预算总额；③ 班费专户当前余额 $\ge$ 本次报销额**。全部满足则同步核增预算已用额、扣减专户余额并写入不可篡改 `EXPENSE` 流水（`fund_transaction`）。

#### （4）模块 04：分级通知发布与必读回执精准督办
- **双主体发布与三级优先级**：支持班委或指导教师发布 `NORMAL`（常规）、`IMPORTANT`（重要）、`URGENT`（紧急督办）三级通知，支持置顶展示（`is_pinned`）及开启必读确认开关（`require_confirm = 1`）。
- **实名回执与未读名单秒级穿透**：通过存储函数 `fn_notice_confirm_rate(notice_id)` 精确核算各通知必读确认率；班委与教师可通过专用反半连接视图 `v_notice_unread_tracker` 秒级穿透查询尚未确认回执的学生名单、宿舍楼栋与联系电话，支持按楼栋生成督办提醒。

#### （5）模块 05：学生请假审批与返校销假闭环
- **多类型请假与活动关联**：支持病假（`SICK`）、事假（`PERSONAL`）与学科竞赛/科研外出公假（`COMPETITION`），记录起止时间、外出目的地（如西丽大学城、丽湖校区特种实验平台、深圳大学总医院等）、紧急联系人、佐证附件及可选关联班级活动（`activity_id`）。
- **四态闭环生命周期**：请假单严格遵循 `PENDING`（待审批）$\to$ `APPROVED`（批准）或 `REJECTED`（驳回），并在学生返校打卡后流转至 `REPORTED_BACK`（已返校销假，记录 `report_back_time`），由 CDC 审计触发器全程留痕。

#### （6）模块 06：零敏感学业成绩隐私保护下的评优申报与限额投票
- **零敏感学业数据与实绩申报**：为切实保护学生个人学业隐私，系统**不采集、不存储、不展示任何课程分数或学业成绩排名**。针对评优项目（`award_poll`），参评学生仅需填报代表性科研竞赛与班务服务实绩项数（`milestone_count`，取值 `0..20`）、荣誉标签与竞选陈述（`award_candidate`），经教师资格审查置为 `QUALIFIED` 后进入正式候选池。
- **防刷票强约束与无记名统计**：投票期内，本班学生对合格候选人投出选票（`award_vote`）。数据库通过唯一索引与触发器防止重复投票及超个人上限投票，同时面向全班隐藏 `voter_student_id` 并签发匿名回执码，借助窗口函数实时生成按得票数、素拓积分与 `milestone_count` 排序的差额排行榜，并实时核算 `66.7%` 法定有效参与人数门槛。

#### （7）模块 07：公告与活动总结中心（1:1 复盘归档与班级文化专栏）
- **活动 1:1 复盘决算归档**：活动结算完成后，负责班委撰写与该活动严格一对一绑定的复盘总结（`activity_summary`），归档实际到场人数、出勤率、实际决算支出、匿名满意度评分与图文纪要，在前端统一集成于 **`公告与总结`（`AnnouncementsView.vue`）** 双标签页中心。
- **四栏班级文化公示专栏**：构建 `class_announcement` 班级公告栏，涵盖班规公约（`RULE`）、同学喜讯（`HONOR`）、班务公示（`PUBLICITY`）及工作简报（`SUMMARY_BULLETIN`），支持头条精选（`is_featured`）与阅读量统计，严格坚持内部治理定位。

---

### 1.4 系统数据流图（DFD）与数据字典概要

#### 1.4.1 顶层数据流图（Level-0 Context DFD）

顶层数据流图将《深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台》抽象为核心处理中枢 `P0`，刻画三类外部实体（班委管理员、本班学生、指导教师与辅导员）与系统之间的输入业务请求流和输出反馈/审计报表流：

```mermaid
flowchart LR
    Committee["外部实体: 班委管理员 (COMMITTEE)"]
    Student["外部实体: 本班学生 (STUDENT)"]
    Teacher["外部实体: 指导教师/辅导员 (TEACHER)"]

    System(("P0: IEEE 荣誉班班级事务与活动管理平台"))

    Committee -->|"F1: 活动CRUD / 签到场次 / 专项预算 / 收缴批次 / 分级通知 / 评优立项 / 公告总结"| System
    System -->|"F2: 考勤结算统计 / 未读督办名单 / 预算执行与班费对账单"| Committee

    Student -->|"F3: 新生注册 / 活动抢报退报 / 口令打卡 / 报销申请 / 必读回执 / 请假销假 / 实绩参评与选票"| System
    System -->|"F4: 个人待办清单 / 活动余量状态 / 个人缴费与申请进度 / 实时评优榜单"| Student

    Teacher -->|"F5: 专项预算批复 / 报销终审意见 / 请假审批意见 / 评优资格审查 / 督导通知"| System
    System -->|"F6: 跨三届督导驾驶舱 / 45000 财务风控预警 / 学情与导师名下学子台账"| Teacher
```

#### 1.4.2 一层核心数据流图（Level-1 Core DFD）

将顶层系统 `P0` 分解为五大核心加工处理子过程（`P1` $\sim$ `P5`）与八大核心逻辑数据存储（`D1` $\sim$ `D8`），清晰展现跨模块数据联动（包括 **“请假数据存储 `D7` 向考勤结算加工 `P2` 提供免签依据”** 以及 **“预算存储 `D4` 与专户存储向报销核销加工 `P3` 提供三重余额风控”** 的关键闭环）：

```mermaid
flowchart TB
    Stu["本班学生 (STUDENT)"]
    Com["班委管理员 (COMMITTEE)"]
    Tch["指导教师/辅导员 (TEACHER)"]

    P1(["P1: 活动全生命周期与防超卖抢报处理"])
    P2(["P2: 口令签到与请假联动考勤结算"])
    P3(["P3: 阳光班费收缴与三重约束报销核销"])
    P4(["P4: 分级通知回执督办与请假销假流转"])
    P5(["P5: 零敏感成绩评优资格审查与防刷票民主选举"])

    D1[("D1: 三届学籍、导师配对与三角色档案库")]
    D2[("D2: 活动主表与报名记录库")]
    D3[("D3: 签到场次与考勤归档库")]
    D4[("D4: 三届阳光专户与专项预算库")]
    D5[("D5: 班费缴费明细与报销单据库")]
    D6[("D6: 只追加不可篡改资金流水库")]
    D7[("D7: 分级通知回执与请假工作流库")]
    D8[("D8: 评优项目、实绩候选人与选票公告库")]

    Com -->|"活动CRUD与名额上限"| P1
    Stu -->|"提交抢报或取消退报"| P1
    D1 -->|"校验学籍、导师与班委权限"| P1
    P1 <-->|"FOR UPDATE 行锁与定时巡检归档"| D2

    Com -->|"开启6位口令与触发结算"| P2
    Stu -->|"输入现场口令打卡"| P2
    D2 -->|"读取有效报名名单"| P2
    D7 -->|"检索已获批关联请假单 (自动免签)"| P2
    P2 -->|"写入考勤结果与总结归档"| D3
    P2 -->|"累加第二课堂积分"| D1

    Com -->|"编制预算与确认班费入账"| P3
    Stu -->|"提交发票报销申请单"| P3
    Tch -->|"审批预算与终审核销报销单"| P3
    P3 <-->|"校验并扣减预算额度与专户余额"| D4
    P3 <-->|"更新缴费回执与报销审核状态"| D5
    P3 -->|"自动追加 INCOME / EXPENSE 审计流水"| D6

    Com -->|"发布必读通知与查询未读名单"| P4
    Stu -->|"确认通知回执 / 发起请假与销假"| P4
    Tch -->|"批复请假单与发布督导通知"| P4
    P4 <-->|"读写通知回执与请假四态记录"| D7

    Com -->|"创建差额评优项目与发布喜报"| P5
    Stu -->|"申报实绩项数与无记名限额投票"| P5
    Tch -->|"审查参评资格 QUALIFIED"| P5
    P5 <-->|"防刷票校验并更新实时得票排行"| D8
```

#### 1.4.3 核心数据字典概要（Data Dictionary Summary）

表 1-2 给出了系统数据流图中核心数据存储（Data Stores）及关键受控数据项的概要定义：

| 字典编号 | 字典对象名称 | 对象类型 | 映射物理表集合 | 核心完整性与精度规则说明 |
| :--- | :--- | :--- | :--- | :--- |
| `DD-S01` | 三届学籍、导师与权限库 | 数据存储 | `class_info`, `student`, `teacher`, `committee_member` | 学号 `student_no`、教工号 `teacher_no` 全局唯一；`student.mentor_teacher_id` 外键关联 `teacher` 并通过 `mentor_remark` 支持异动归档；`password_hash VARCHAR(255)` 支持 PBKDF2-SHA256 加盐迭代哈希（兼容 64 位 SHA-256 种子平滑升级） |
| `DD-S02` | 第二课堂活动与报名库 | 数据存储 | `activity_category`, `activity`, `activity_registration` | 强制 `0 <= current_participants <= max_participants`；`(activity_id, student_id)` 唯一防重报；支持未结算安全删除与已结算触发器保护 |
| `DD-S03` | 考勤场次与复盘归档库 | 数据存储 | `checkin_session`, `checkin_record`, `activity_summary` | 口令码 `CHAR(6)`；`(session_id, student_id)` 唯一考勤；`activity_summary` 与活动严格 1:1 归档 |
| `DD-S04` | 三届阳光专户与预算库 | 数据存储 | `class_fund_account`, `fund_budget` | 全部金额字段统一采用定点数 `DECIMAL(10,2)` 杜绝浮点精度误差；强制 `0 <= used_amount <= planned_amount` |
| `DD-S05` | 班费收缴与支出报销库 | 数据存储 | `fee_collection_batch`, `fee_payment`, `expense_claim` | 报销单号 `claim_no` 唯一；报销单严禁已批回退，审批通过必同步核减预算与总账 |
| `DD-S06` | 阳光班费审计流水库 | 数据存储 | `fund_transaction` | 流水号 `trans_no` 唯一；记录记账后余额快照 `balance_after`；触发器锁定 **只追加不可删改** |
| `DD-S07` | 分级通知与请假工作流库 | 数据存储 | `notice`, `notice_read`, `leave_request` | 通知至少具备班委或教师其一发布源；请假结束时间必大于开始时间，支持关联活动免签 |
| `DD-S08` | 零敏感成绩评优与公告库 | 数据存储 | `award_poll`, `award_candidate`, `award_vote`, `class_announcement` | **零敏感成绩设计**：`milestone_count`（`INT` 限 `0..20`）替代传统分数；`(candidate_id, voter_student_id)` 唯一且受单人总票数上限约束 |
| `DD-S09` | JSON CDC 防篡改审计链库 | 数据存储 | `sys_audit_change_log` | 原生 `JSON` 捕获敏感审批状态前后镜像；`prev_hash -> entry_hash` SHA-256 链式防篡改摘要唯一（`uk_cdc_entry_hash`） |

---

## 第 2 章 概念结构设计（Conceptual Database Design — CDM）

概念结构设计独立于具体的数据库管理系统（DBMS），旨在对深圳大学人工智能（IEEE荣誉班）三届班级治理业务领域中的信息对象及其语义关联进行高层抽象。本项目使用 **SAP PowerDesigner 16.7** 采用 **`E/R + Merise`** 复合建模表示法完成概念数据模型（`models/IEEE_Class_Affairs_Platform.cdm`），严格超出课程设计“不少于 20 个实体”的高阶要求，共抽象出 **22 个概念实体（21 个核心业务实体 + 1 个防篡改 JSON CDC 审计哈希链实体 `sys_audit_change_log`）** 与 **2 个带自身属性的 Merise 多对多关联（Association）**，对应画布 **24 个无重叠概念节点**。

### 2.1 22 个概念实体定义与属性明细

按照高内聚、低耦合的领域驱动划分原则，22 个概念实体归属于四大核心业务子域及系统治理审计域，各实体的编码（Code）、中文名称（Name）、主标识符（Primary Identifier）及属性清单如表 2-1 所示：

| 序号 | 所属业务域 | 实体编码 (Code) | 实体中文名 (Name) | 主标识符 (PK) | 候选标识符 (UK) | 全部业务属性集合（不含外键迁移属性） |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 01 | 组织与角色域 | `class_info` | 班级基础信息 | `class_id` | `class_code` | `class_code`, `class_name`, `grade_year`, `major_name`, `department_name`, `student_count`, `advisor_summary`, `created_at` |
| 02 | 组织与角色域 | `student` | 学生学籍与账户 | `student_id` | `student_no` | `student_no`, `real_name`, `password_hash`, `gender`, `phone`, `email`, `dorm_room`, `political_status`, `activity_points`, `account_status`, `avatar_color`, `mentor_remark`, `created_at` |
| 03 | 组织与角色域 | `teacher` | 指导教师与辅导员 | `teacher_id` | `teacher_no` | `teacher_no`, `real_name`, `password_hash`, `role_type`, `title_name`, `phone`, `email`, `office_room`, `research_area`, `created_at` |
| 04 | 组织与角色域 | `committee_member` | 班委任职与权限 | `committee_id` | `student_id` (1:1) | `position_name`, `perm_scope`, `term_name`, `appointed_date`, `duty_desc`, `is_active` |
| 05 | 活动与考勤域 | `activity_category` | 班级活动分类字典 | `category_id` | `category_name`, `category_code` | `category_name`, `category_code`, `default_points`, `badge_color`, `sort_order` |
| 06 | 活动与考勤域 | `activity` | 班级活动主信息 | `activity_id` | — | `title`, `subtitle`, `location`, `start_time`, `end_time`, `reg_deadline`, `max_participants`, `current_participants`, `reward_points`, `is_mandatory`, `activity_status`, `cover_tag`, `description`, `created_at` |
| 07 | 活动与考勤域 | `activity_registration` | 活动报名记录 | `reg_id` | `(activity_id, student_id)` | `reg_status`, `apply_remark`, `registered_at`, `cancelled_at` |
| 08 | 活动与考勤域 | `checkin_session` | 活动考勤签到场次 | `session_id` | — | `session_title`, `checkin_code`, `valid_from`, `valid_until`, `checkin_method`, `session_status`, `created_at` |
| 09 | 活动与考勤域 | `checkin_record` | 学生签到考勤明细 | `checkin_id` | `(session_id, student_id)` | `attendance_status`, `checkin_time`, `points_awarded`, `operator_note` |
| 10 | 活动与考勤域 | `activity_summary` | 活动复盘总结归档 | `summary_id` | `activity_id` (1:1) | `actual_participants`, `attendance_rate`, `actual_expense`, `satisfaction_score`, `highlights`, `summary_content`, `attachment_name`, `published_at` |
| 11 | 阳光班费财务域 | `class_fund_account` | 班级阳光账本总账户 | `account_id` | `class_id` (1:1) | `account_name`, `bank_or_channel`, `current_balance`, `total_income`, `total_expense`, `warning_threshold`, `updated_at` |
| 12 | 阳光班费财务域 | `fund_budget` | 班费专项预算申报 | `budget_id` | — | `term_name`, `budget_title`, `budget_category`, `planned_amount`, `used_amount`, `budget_desc`, `approval_status`, `approval_comment`, `approved_at`, `created_at` |
| 13 | 阳光班费财务域 | `fee_collection_batch` | 班费统一收缴批次 | `batch_id` | — | `batch_title`, `term_name`, `amount_per_student`, `total_target_count`, `paid_count`, `due_date`, `batch_status`, `created_at` |
| 14 | 阳光班费财务域 | `expense_claim` | 班费支出报销申请单 | `claim_id` | `claim_no` | `claim_no`, `claim_title`, `claim_amount`, `invoice_no`, `vendor_name`, `expense_date`, `claim_reason`, `audit_status`, `audit_opinion`, `audited_at`, `created_at` |
| 15 | 阳光班费财务域 | `fund_transaction` | 班费不可篡改流水账 | `trans_id` | `trans_no` | `trans_no`, `trans_type`, `amount`, `balance_after`, `ref_type`, `ref_id`, `counterparty`, `summary`, `trans_time` |
| 16 | 日常民主治理域 | `notice` | 分级通知与必读督办 | `notice_id` | — | `notice_level`, `category_tag`, `title`, `content`, `require_confirm`, `confirm_deadline`, `is_pinned`, `published_at` |
| 17 | 日常民主治理域 | `leave_request` | 学生请假销假工作流 | `leave_id` | `leave_no` | `leave_no`, `leave_type`, `start_time`, `end_time`, `destination`, `emergency_contact`, `reason`, `proof_file_name`, `approval_status`, `review_comment`, `reviewed_at`, `report_back_time`, `created_at` |
| 18 | 日常民主治理域 | `award_poll` | 评优评先投票项目 | `poll_id` | — | `poll_title`, `term_name`, `poll_category`, `award_quota`, `max_votes_per_student`, `is_anonymous`, `description`, `start_time`, `end_time`, `poll_status` |
| 19 | 日常民主治理域 | `award_candidate` | 评优候选人申报表 | `candidate_id` | `(poll_id, student_id)` | `milestone_count`, `honor_tags`, `achievement_statement`, `qualify_status`, `review_remark`, `vote_count`, `applied_at` |
| 20 | 日常民主治理域 | `award_vote` | 评优民主投票选票表 | `vote_id` | `(candidate_id, voter_student_id)` | `voter_comment`, `voted_at` |
| 21 | 日常民主治理域 | `class_announcement` | 班级规章与喜报公告 | `announcement_id` | — | `announcement_type`, `title`, `summary_excerpt`, `content`, `is_featured`, `view_count`, `published_at` |
| 22 | 系统治理与审计域 | `sys_audit_change_log` | 防篡改 JSON CDC 审计哈希链 | `audit_id` | `entry_hash` | `table_name`, `record_pk`, `operation_type`, `actor_desc`, `changed_fields`, `old_row_json`, `new_row_json`, `prev_hash`, `entry_hash`, `created_at` |

> [!NOTE]
> **零敏感学业数据隐私保护设计与 Merise 关联建模说明**：
> 1. **零敏感成绩架构**：在 `award_candidate` 实体中刻意不设任何课程成绩或个人排名属性，而是采用 **`milestone_count`**（代表性科研竞赛与班务服务实绩项数）配合 `honor_tags` 与 `achievement_statement` 刻画综合贡献；同时 `student` 实体通过 `mentor_teacher_id` 外键关联 `teacher` 并保留 `mentor_remark` 记录“已换导师 / 导师离职 / 待分配导师”等真实学业导师异动状态。
> 2. **实体与 Merise Association 区分**：`award_candidate` 被下游 `award_vote` 一对多引用，`activity_registration`、`checkin_record` 与 `award_vote` 作为独立核心考核凭证管理；而 **“学生阅读确认通知（`notice_read`）”** 与 **“学生缴纳班费（`fee_payment`）”** 是纯粹的二元交互事实，采用 PowerDesigner `E/R + Merise` 中的 **Association（带属性多对多关联）** 表达，转换 LDM/PDM 时自动生成以双外键为联合主键的关系表。第 22 个实体 `sys_audit_change_log` 通过 4 个 `AFTER UPDATE` CDC 触发器执行弱耦合捕获，不向业务表挂载外键。

---

### 2.2 实体间联系设计（1:1 主导端分析、1:N 联系与 Merise M:N 关联）

在 `IEEE_Class_Affairs_Platform.cdm` 中，22 个概念实体之间共建立了 **3 组一对一（1:1）联系**、**39 条一对多（1:N）联系（含下表 26 条核心业务主干 1:N 联系及 13 条班级归属/双源发布/监督外键联系）** 以及 **2 组带自身属性的 Merise 多对多（M:N）关联（4 条 Association Link）**，在逻辑模型 LDM 与物理模型 PDM 中严格对齐为全部 **46 条外键约束（实测 0 孤儿记录）**，详见第 3、4 章。

#### 2.2.1 3 组一对一（1:1）联系与 Dominant Role（主导端）深度分析

在 PowerDesigner CDM 中建模 `One-one (1:1)` 联系时，若未显式指定 **主导角色（Dominant Role）**，转换生成 PDM 时会在左右两张物理表中**双向互相注入对方的外键**，导致严重的循环外键依赖（Circular Foreign Key Dependency）。本项目对全部 3 组 1:1 联系均严格设定了存在先决端为 Dominant Role：

| 序号 | 联系名称与编码 | 主导端实体 (Dominant Role, `1,1` 被参照端) | 从属端实体 (Dependent Side, `0,1` 持外键端) | 基数比 | 业务语义与单向外键生成机制分析 |
| :---: | :--- | :--- | :--- | :---: | :--- |
| 01 | 学生任职班委 (`rel_stu_committee`) | `student`（先有在籍学生，未必人人当选班委：`0..1`） | `committee_member`（任一班委必对应唯一在籍学生：`1..1`） | `1 : 1` | 设定 `student -> committee_member` 为 Dominant Role，仅在 `committee_member` 中生成 `student_id NOT NULL UNIQUE` 外键，消除双向循环依赖 |
| 02 | 班级开设阳光专户 (`rel_class_fund_acc`) | `class_info`（先建立行政班级建制：`0..1`） | `class_fund_account`（每个阳光班费专户必唯一归属一个班级：`1..1`） | `1 : 1` | 设定 `class_info -> class_fund_account` 为 Dominant Role，仅在 `class_fund_account` 中生成 `class_id NOT NULL UNIQUE` 外键，确保“一班一专户” |
| 03 | 活动复盘归档 (`rel_act_summary`) | `activity`（先举办班级活动，未结束活动暂无总结：`0..1`） | `activity_summary`（每份复盘决算总结必唯一对应一场活动：`1..1`） | `1 : 1` | 设定 `activity -> activity_summary` 为 Dominant Role，仅在 `activity_summary` 中生成 `activity_id NOT NULL UNIQUE` 外键，支持级联维护 |

#### 2.2.2 核心业务一对多（1:N）联系明细（含第 39 条导师联系 `fk_student_mentor`）

表 2-2 详列了概念模型中连接四大业务域的核心业务一对多（1:N）联系及其两端基数（Cardinality）：

| 编号 | 一端（父实体 `1`） | 多端（子实体 `N`） | 父端基数 | 子端基数 | 联系语义描述 | 转换后子表外键列 |
| :---: | :--- | :--- | :---: | :---: | :--- | :--- |
| R01 | `class_info` | `student` | `1,1` | `0,n` | 一个班级拥有多名在籍学生 | `student.class_id` |
| R02 | `class_info` | `teacher` | `1,1` | `0,n` | 一个班级配备多名指导教师（班主任/辅导员/学业导师） | `teacher.class_id` |
| R03 | `teacher` | `student` | `0,1` | `0,n` | 一位学业导师指导多名 IEEE 荣誉班本科生（含待分配可空） | `student.mentor_teacher_id` |
| R04 | `class_info` | `activity` | `1,1` | `0,n` | 一个班级组织多场第二课堂活动 | `activity.class_id` |
| R05 | `activity_category` | `activity` | `1,1` | `0,n` | 一种活动分类下包含多场具体活动 | `activity.category_id` |
| R06 | `committee_member` | `activity` | `1,1` | `0,n` | 一名班委策划发布多场班级活动 | `activity.publisher_id` |
| R07 | `fund_budget` | `activity` | `0,1` | `0,n` | 一项专项预算可支撑零或多场有经费活动（无经费活动为空） | `activity.budget_id` |
| R08 | `activity` | `activity_registration` | `1,1` | `0,n` | 一场活动接收多条学生报名记录 | `activity_registration.activity_id` |
| R09 | `student` | `activity_registration` | `1,1` | `0,n` | 一名学生报名参与多场班级活动 | `activity_registration.student_id` |
| R10 | `activity` | `checkin_session` | `1,1` | `0,n` | 一场活动可开启一个或多个考勤签到场次 | `checkin_session.activity_id` |
| R11 | `committee_member` | `checkin_session` | `1,1` | `0,n` | 一名班委开启多个现场签到场次 | `checkin_session.creator_id` |
| R12 | `checkin_session` | `checkin_record` | `1,1` | `0,n` | 一个签到场次产生多条学生考勤结果明细 | `checkin_record.session_id` |
| R13 | `student` | `checkin_record` | `1,1` | `0,n` | 一名学生拥有多场次考勤打卡与积分记录 | `checkin_record.student_id` |
| R14 | `class_fund_account` | `fund_budget` | `1,1` | `0,n` | 一个阳光班费专户下编制多项专项经费预算 | `fund_budget.account_id` |
| R15 | `committee_member` | `fund_budget` | `1,1` | `0,n` | 一名班委申报多项班费专项预算 | `fund_budget.applicant_id` |
| R16 | `teacher` | `fund_budget` | `0,1` | `0,n` | 一名指导教师审批多项专项预算（待审时为空） | `fund_budget.approver_id` |
| R17 | `class_fund_account` | `fee_collection_batch` | `1,1` | `0,n` | 一个班费专户发起多批次统一班费收缴 | `fee_collection_batch.account_id` |
| R18 | `fund_budget` | `expense_claim` | `1,1` | `0,n` | 一项获批专项预算下挂靠多笔支出报销申请单 | `expense_claim.budget_id` |
| R19 | `student` | `expense_claim` | `1,1` | `0,n` | 一名经办学生可提交多张采购报销单 | `expense_claim.applicant_id` |
| R20 | `teacher` | `expense_claim` | `0,1` | `0,n` | 一名指导教师终审多笔报销申请单 | `expense_claim.auditor_teacher_id` |
| R21 | `class_fund_account` | `fund_transaction` | `1,1` | `0,n` | 一个班费专户沉淀多条不可篡改收支审计流水 | `fund_transaction.account_id` |
| R22 | `class_info` | `notice` | `1,1` | `0,n` | 一个班级发布多条分级通知与督办事项 | `notice.class_id` |
| R23 | `student` | `leave_request` | `1,1` | `0,n` | 一名学生提交多张请假与返校销假单（另含审批导师及可选免签活动引用） | `leave_request.student_id` |
| R24 | `award_poll` | `award_candidate` | `1,1` | `0,n` | 一个评优项目包含多名申报参评候选人 | `award_candidate.poll_id` |
| R25 | `student` | `award_candidate` | `1,1` | `0,n` | 一名优秀学生可参评多个不同奖项项目 | `award_candidate.student_id` |
| R26 | `award_candidate` | `award_vote` | `1,1` | `0,n` | 一名候选人获得多张本班同学投出的民主选票 | `award_vote.candidate_id` |

*(注：在物理实现层，除上述核心业务主干联系外，`class_fund_account.manager_id`、`activity_summary.author_id`、`fee_collection_batch.creator_id`、`notice.(publisher_committee_id, publisher_teacher_id)`、`leave_request.(activity_id, reviewer_teacher_id)`、`award_poll.(class_id, creator_id, supervisor_teacher_id)`、`award_vote.voter_student_id`、`class_announcement.(class_id, author_committee_id)` 亦全部建立严格物理外键约束，总计 46 条物理外键，详见第 4 章。)*

#### 2.2.3 2 组带自身属性的 Merise 多对多（M:N）关联设计

在 PowerDesigner 的 `E/R + Merise` 模式下，两个强实体之间若存在多对多交互且该交互行为本身携带业务属性，使用圆角关联框（`Association`）加无向关联连接线（`Association Link`）建模最为精准：

1. **班费缴纳回执关联 `fee_payment`（关联实体：`fee_collection_batch` $\times$ `student`，基数 `0,n` : `0,n`）**
   - **多对多语义**：一个班费收缴批次面向所属班级全体在籍学生收缴（`1 -> N`），每名学生在不同学期会参与多个收缴批次（`1 -> N`）。
   - **关联自身属性**：实际到账金额 `paid_amount`（`DECIMAL(10,2)`）、缴费状态 `pay_status`（`UNPAID`/`PAID`）、缴费渠道 `pay_channel`（支付宝班级小荷包/微信群收款/深大校园卡）、核验入账时间 `paid_at` 及凭证备注 `remark`。

2. **必读通知阅读回执关联 `notice_read`（关联实体：`notice` $\times$ `student`，基数 `0,n` : `0,n`）**
   - **多对多语义**：一条班级必读通知需要被全班多名学生阅读确认（`1 -> N`），一名学生在学期内会阅读确认多条班级通知（`1 -> N`）。
   - **关联自身属性**：阅读确认时间戳 `read_time`（`DATETIME`）、学生回执附言 `confirm_remark`（如“已认真阅读并严格遵守”）与回执设备标识 `device_info`。

---

### 2.3 分域局部 E-R 图与全局概念 E-R 拓扑图

为保证复杂概念模型的可读性与学术规范性，下面首先按四大业务子域绘制包含关键属性的**局部概念 E-R 图**，最后给出展现全库 22 个概念实体与 2 个多对多关联（共 24 个画布概念节点）交互关系的**全局概念 E-R 拓扑总图**。

#### （1）子域 A：班级组织架构、三届学籍、BDSC 导师制与班委任职局部 E-R 图

```mermaid
erDiagram
    class_info ||--o{ student : "1:N 拥有在籍学子"
    class_info ||--o{ teacher : "1:N 配备导师团"
    teacher |o--o{ student : "0..1:N 指导学业 (fk_student_mentor)"
    student ||--o| committee_member : "1:1 任职班委 (Dominant: student)"

    class_info {
        int class_id PK "班级主键"
        varchar class_code UK "官方班号 (IEEE202401/202501/202601)"
        varchar class_name "班级官方全称"
        int grade_year "入学年级"
        varchar major_name "所属专业"
        int student_count "在籍人数 (60/62/49)"
    }

    student {
        int student_id PK "学生主键"
        int class_id FK "所属班级ID"
        int mentor_teacher_id FK "学业导师ID (可空)"
        varchar mentor_remark "导师异动备注"
        varchar student_no UK "真实10位学号"
        varchar real_name "真实姓名"
        varchar password_hash "PBKDF2-SHA256加盐哈希"
        enum gender "性别 M或F"
        varchar dorm_room "宿舍号"
        varchar political_status "政治面貌"
        int activity_points "第二课堂累计积分"
        enum account_status "ACTIVE或SUSPENDED"
    }

    teacher {
        int teacher_id PK "教师主键"
        int class_id FK "主责班级ID"
        varchar teacher_no UK "教工号"
        varchar real_name "教师真实姓名"
        enum role_type "HEAD_TEACHER/COUNSELOR/ACADEMIC_ADVISOR"
        varchar title_name "职称头衔"
        varchar office_room "办公室"
    }

    committee_member {
        int committee_id PK "班委主键"
        int student_id FK "唯一关联学生 UK"
        varchar position_name "班委职务名称"
        enum perm_scope "ALL/FINANCE/ACTIVITY/ACADEMIC/PUBLICITY"
        varchar term_name "任职届次"
        tinyint is_active "在任标志"
    }
```

#### （2）子域 B：第二课堂活动、防超卖报名、口令签到与复盘归档局部 E-R 图

```mermaid
erDiagram
    activity_category ||--o{ activity : "1:N 分类归属"
    committee_member ||--o{ activity : "1:N 组织发布"
    fund_budget |o--o{ activity : "0..1:N 经费支撑"
    activity ||--o{ activity_registration : "1:N 接收抢报"
    student ||--o{ activity_registration : "1:N 提交报名"
    activity ||--o{ checkin_session : "1:N 开启签到场次"
    committee_member ||--o{ checkin_session : "1:N 创建口令"
    checkin_session ||--o{ checkin_record : "1:N 产生考勤明细"
    student ||--o{ checkin_record : "1:N 签到与获分"
    activity ||--o| activity_summary : "1:1 复盘归档 (Dominant: activity)"

    activity_category {
        int category_id PK "分类主键"
        varchar category_name UK "分类名称"
        varchar category_code UK "分类编码"
        int default_points "默认积分"
    }

    activity {
        int activity_id PK "活动主键"
        int category_id FK "分类ID"
        int publisher_id FK "发布班委ID"
        int budget_id FK "关联预算ID"
        varchar title "活动主标题"
        datetime reg_deadline "报名截止时间"
        int max_participants "名额上限"
        int current_participants "当前有效人数"
        int reward_points "奖励积分"
        enum activity_status "OPEN或FULL或ENDED"
    }

    activity_registration {
        int reg_id PK "报名主键"
        int activity_id FK "联合唯一 UK1"
        int student_id FK "联合唯一 UK2"
        enum reg_status "REGISTERED或CANCELLED"
        datetime registered_at "报名时间"
    }

    checkin_session {
        int session_id PK "场次主键"
        int activity_id FK "所属活动"
        char checkin_code "6位核验口令码"
        datetime valid_from "开启时间"
        datetime valid_until "截止时间"
        enum session_status "ACTIVE或SETTLED"
    }

    checkin_record {
        int checkin_id PK "考勤主键"
        int session_id FK "联合唯一 UK1"
        int student_id FK "联合唯一 UK2"
        enum attendance_status "PRESENT或LATE或LEAVE或ABSENT"
        int points_awarded "实发积分"
    }

    activity_summary {
        int summary_id PK "总结主键"
        int activity_id FK "唯一关联活动 UK"
        int actual_participants "实到人数"
        decimal attendance_rate "出勤率百分比"
        decimal actual_expense "实际决算支出"
        decimal satisfaction_score "满意度均分"
    }
```

#### （3）子域 C：阳光班费专户、统一收缴、专项预算报销与不可篡改流水局部 E-R 图

```mermaid
erDiagram
    class_info ||--o| class_fund_account : "1:1 阳光专户 (Dominant: class_info)"
    committee_member ||--o{ class_fund_account : "1:N 专户主管"
    class_fund_account ||--o{ fund_budget : "1:N 编制专项预算"
    committee_member ||--o{ fund_budget : "1:N 预算申报"
    teacher |o--o{ fund_budget : "0..1:N 预算审批"
    class_fund_account ||--o{ fee_collection_batch : "1:N 发起收缴批次"
    fee_collection_batch ||--o{ fee_payment : "M:N 批次应缴回执"
    student ||--o{ fee_payment : "M:N 学生缴纳班费"
    fund_budget ||--o{ expense_claim : "1:N 挂靠报销单"
    student ||--o{ expense_claim : "1:N 经办申报"
    teacher |o--o{ expense_claim : "0..1:N 财务终审"
    class_fund_account ||--o{ fund_transaction : "1:N 只追加审计流水"

    class_fund_account {
        int account_id PK "专户主键"
        int class_id FK "唯一所属班级 UK"
        decimal current_balance "实时可用余额"
        decimal total_income "累计总收入"
        decimal total_expense "累计总支出"
        decimal warning_threshold "低水位预警线"
    }

    fund_budget {
        int budget_id PK "预算主键"
        int account_id FK "所属专户"
        varchar budget_title "专项预算标题"
        decimal planned_amount "核定预算总额"
        decimal used_amount "累计已用额度"
        enum approval_status "PENDING或APPROVED或REJECTED"
    }

    fee_collection_batch {
        int batch_id PK "批次主键"
        int account_id FK "入账专户"
        decimal amount_per_student "人均应缴金额"
        int total_target_count "应缴总人数"
        int paid_count "已缴人数"
        enum batch_status "COLLECTING或CLOSED"
    }

    fee_payment {
        int batch_id PK "联合主外键 PK1"
        int student_id PK "联合主外键 PK2"
        decimal paid_amount "实缴金额"
        enum pay_status "UNPAID或PAID"
        varchar pay_channel "支付渠道"
        datetime paid_at "核验入账时间"
    }

    expense_claim {
        int claim_id PK "报销单主键"
        int budget_id FK "挂靠预算ID"
        varchar claim_no UK "唯一报销单号"
        decimal claim_amount "申请报销金额"
        varchar invoice_no "税务电子发票号"
        enum audit_status "PENDING或APPROVED或REJECTED"
    }

    fund_transaction {
        int trans_id PK "流水主键"
        int account_id FK "所属专户"
        varchar trans_no UK "唯一审计流水号"
        enum trans_type "INCOME或EXPENSE"
        decimal amount "发生额"
        decimal balance_after "交易后实时结余"
        enum ref_type "OPENING或FEE_PAYMENT或EXPENSE_CLAIM"
    }
```

#### （4）子域 D：分级必读通知、请假销假、民主评优与班级公告局部 E-R 图

```mermaid
erDiagram
    notice ||--o{ notice_read : "M:N 必读确认回执"
    student ||--o{ notice_read : "M:N 阅读提交回执"
    student ||--o{ leave_request : "1:N 发起请假销假"
    activity |o--o{ leave_request : "0..1:N 关联活动免签"
    teacher |o--o{ leave_request : "0..1:N 审批请假"
    award_poll ||--o{ award_candidate : "1:N 候选人参评"
    student ||--o{ award_candidate : "1:N 提交竞选材料"
    award_candidate ||--o{ award_vote : "1:N 获得选票"
    student ||--o{ award_vote : "1:N 实名防刷匿名投票"
    committee_member ||--o{ class_announcement : "1:N 撰稿发布公告"

    notice {
        int notice_id PK "通知主键"
        enum notice_level "NORMAL或IMPORTANT或URGENT"
        varchar title "通知标题"
        tinyint require_confirm "是否必读回执"
        datetime confirm_deadline "确认截止时间"
    }

    notice_read {
        int notice_id PK "联合主外键 PK1"
        int student_id PK "联合主外键 PK2"
        datetime read_time "回执时间"
        varchar confirm_remark "确认附言"
    }

    leave_request {
        int leave_id PK "请假主键"
        int student_id FK "请假学生"
        int activity_id FK "关联免签活动"
        varchar leave_no UK "唯一请假单号"
        enum leave_type "SICK或PERSONAL或COMPETITION"
        enum approval_status "PENDING至REPORTED_BACK四态"
    }

    award_poll {
        int poll_id PK "评优项目主键"
        varchar poll_title "评优项目名称"
        int award_quota "差额当选名额"
        int max_votes_per_student "每人限投票数"
        enum poll_status "UPCOMING或VOTING或ENDED"
    }

    award_candidate {
        int candidate_id PK "候选记录主键"
        int poll_id FK "联合唯一 UK1"
        int student_id FK "联合唯一 UK2"
        int milestone_count "实绩项数 (0-20)"
        enum qualify_status "资格审查状态"
        int vote_count "累计有效得票"
    }

    award_vote {
        int vote_id PK "选票主键"
        int candidate_id FK "联合唯一 UK1"
        int voter_student_id FK "联合唯一 UK2"
        varchar voter_comment "匿名推荐评语"
    }

    class_announcement {
        int announcement_id PK "公告主键"
        enum announcement_type "RULE或HONOR或PUBLICITY等"
        varchar title "公告标题"
        tinyint is_featured "是否精选头条"
    }
```

#### （5）全系统 24 关系全局概念 E-R 拓扑总图（Global Topological Overview）

下图展示了全库 22 个概念实体（21 个核心业务实体 + 1 个防篡改 JSON CDC 审计哈希链实体 `sys_audit_change_log`）与 2 个带属性多对多关联表（共 **24 个画布关系节点**）围绕 `class_info`、`student`、`committee_member`、`teacher` 四大主干枢纽交织而成的完整全域拓扑结构（其中虚线表示由数据库内核 4 个 `AFTER UPDATE` CDC 触发器驱动的弱耦合事件捕获关系，不引入物理外键死锁依赖）：

```mermaid
erDiagram
    class_info ||--o{ student : "1:N"
    class_info ||--o{ teacher : "1:N"
    teacher |o--o{ student : "0..1:N 学业导师"
    class_info ||--o| class_fund_account : "1:1"
    class_info ||--o{ activity : "1:N"
    class_info ||--o{ notice : "1:N"
    class_info ||--o{ award_poll : "1:N"
    class_info ||--o{ class_announcement : "1:N"

    student ||--o| committee_member : "1:1"
    student ||--o{ activity_registration : "1:N"
    student ||--o{ checkin_record : "1:N"
    student ||--o{ fee_payment : "1:N (M:N端)"
    student ||--o{ expense_claim : "1:N"
    student ||--o{ notice_read : "1:N (M:N端)"
    student ||--o{ leave_request : "1:N"
    student ||--o{ award_candidate : "1:N"
    student ||--o{ award_vote : "1:N"

    committee_member ||--o{ class_fund_account : "1:N 主管"
    committee_member ||--o{ fund_budget : "1:N 编制"
    committee_member ||--o{ fee_collection_batch : "1:N 发起"
    committee_member ||--o{ activity : "1:N 发布"
    committee_member ||--o{ checkin_session : "1:N 开启"
    committee_member ||--o{ activity_summary : "1:N 执笔"
    committee_member |o--o{ notice : "0..1:N 发布"
    committee_member ||--o{ award_poll : "1:N 组织"
    committee_member ||--o{ class_announcement : "1:N 撰稿"

    teacher |o--o{ fund_budget : "0..1:N 审批"
    teacher |o--o{ expense_claim : "0..1:N 终审"
    teacher |o--o{ notice : "0..1:N 发布"
    teacher |o--o{ leave_request : "0..1:N 批复"
    teacher |o--o{ award_poll : "0..1:N 监督"

    activity_category ||--o{ activity : "1:N"
    fund_budget |o--o{ activity : "0..1:N"
    activity ||--o{ activity_registration : "1:N"
    activity ||--o{ checkin_session : "1:N"
    activity ||--o| activity_summary : "1:1"
    activity |o--o{ leave_request : "0..1:N 免签"
    checkin_session ||--o{ checkin_record : "1:N"

    class_fund_account ||--o{ fund_budget : "1:N"
    class_fund_account ||--o{ fee_collection_batch : "1:N"
    class_fund_account ||--o{ fund_transaction : "1:N"
    fee_collection_batch ||--o{ fee_payment : "1:N (M:N端)"
    fund_budget ||--o{ expense_claim : "1:N"

    notice ||--o{ notice_read : "1:N (M:N端)"
    award_poll ||--o{ award_candidate : "1:N"
    award_candidate ||--o{ award_vote : "1:N"

    fund_budget ||..o{ sys_audit_change_log : "CDC触发捕获"
    expense_claim ||..o{ sys_audit_change_log : "CDC触发捕获"
    leave_request ||..o{ sys_audit_change_log : "CDC触发捕获"
    award_candidate ||..o{ sys_audit_change_log : "CDC触发捕获"
```

> [!TIP]
> **PowerDesigner 概念模型矢量图插槽（图 2-5）**：提交 Word 终稿时，建议在此处插入由 `models/IEEE_Class_Affairs_Platform.cdm` 在 PowerDesigner 16.7 中通过 `Edit -> Export Image...` 导出的无损 `.emf` 矢量图（24 个画布概念节点、0 重叠，详见文末「Lab 04 交付物与插图核验自查表」与 [PowerDesigner操作与截图导出保姆级指南.md](./PowerDesigner操作与截图导出保姆级指南.md)）。

---
## 第 3 章 逻辑结构设计与范式规范化证明（Logical Design & Normalization）

逻辑结构设计的任务是将概念结构设计阶段产出的独立于 DBMS 的 E-R 模型（CDM），按照关系代数与映射规则转换为符合关系数据库理论规范的逻辑数据模型（`models/IEEE_Class_Affairs_Platform.ldm`，含 **24 个逻辑实体与 46 条关系**），并运用函数依赖（Functional Dependency）理论对其规范化程度进行严格数学证明。

### 3.1 E-R 图向关系模式的转换规则与 24 个完整关系模式列表

#### 3.1.1 形式化转换规则

1. **强实体与独立业务实体的转换规则**：每一个核心业务实体独立转换为一个关系模式，实体的全部原子属性成为关系模式的属性，实体的主标识符（Primary Identifier）成为关系模式的主码（Primary Key, `PK`），实体的次选业务唯一标识符（如学号、工号、单据号）映射为关系的候选码（Candidate Key / `UNIQUE KEY`）。
2. **一对一（1:1）联系的转换规则**：基于第 2.2.1 节确立的主导端（Dominant Role），**不新增独立关系表**，而是将主导端（`1,1` 被参照端）的主码合并至从属端（`0,1` 依赖端）关系模式中作为外码（Foreign Key, `FK`），并同时对该外码施加 `NOT NULL` 与 `UNIQUE` 唯一约束（构成从属端关系的另一单属性候选码）。
3. **一对多（1:N）联系的转换规则**：将 `1` 端父实体的主码合并至 `N` 端子实体的关系模式中作为外码（`FK`）。若子实体在业务上强制参与该联系（基数 `1,1`），则外码设为 `NOT NULL`；若为可选关联（基数 `0,1`，如待分配导师学生 `student.mentor_teacher_id`、无经费活动 `activity.budget_id`、待审批单据 `approver_id`、非关联特定活动的日常请假 `activity_id`），则外码允许为 `NULL` 并配合 `ON DELETE SET NULL` 策略。
4. **带自身属性的 Merise 多对多（M:N）关联转换规则**：每个多对多关联独立转换为一个关系模式，其主码由所关联两端实体的主码并集组成**最小联合主码** $(PK_A, PK_B)$，两端主码分别同时作为参照各自父实体的外码，并将关联自身的业务属性并入该关系模式。

#### 3.1.2 全系统 24 个关系模式完整形式化列表

遵循标准《数据库系统概论》表示规范，以下列出全库 **24 个关系模式** $R_1 \sim R_{24}$（其中粗体带 `[PK]` 为主码，带 `[UK]` 为候选码/唯一约束，斜体带 `[FK]` 为外码及参照目标）：

1. **班级基础信息** $R_1$：`class_info`(**class_id [PK]**, class_code [UK], class_name, grade_year, major_name, department_name, student_count, advisor_summary, created_at)
2. **学生学籍与账户** $R_2$：`student`(**student_id [PK]**, *class_id [FK $\to$ class_info.class_id]*, student_no [UK], real_name, password_hash, gender, phone, email, dorm_room, political_status, activity_points, account_status, avatar_color, *mentor_teacher_id [FK $\to$ teacher.teacher_id]*, mentor_remark, created_at)
3. **指导教师与辅导员** $R_3$：`teacher`(**teacher_id [PK]**, *class_id [FK $\to$ class_info.class_id]*, teacher_no [UK], real_name, password_hash, role_type, title_name, phone, email, office_room, research_area, created_at)
4. **班委任职与权限（1:1 从属表）** $R_4$：`committee_member`(**committee_id [PK]**, *student_id [UK, FK $\to$ student.student_id]*, position_name, perm_scope, term_name, appointed_date, duty_desc, is_active)
5. **班级活动分类字典** $R_5$：`activity_category`(**category_id [PK]**, category_name [UK], category_code [UK], default_points, badge_color, sort_order)
6. **班级活动主信息** $R_6$：`activity`(**activity_id [PK]**, *class_id [FK $\to$ class_info.class_id]*, *category_id [FK $\to$ activity_category.category_id]*, *publisher_id [FK $\to$ committee_member.committee_id]*, *budget_id [FK $\to$ fund_budget.budget_id]*, title, subtitle, location, start_time, end_time, reg_deadline, max_participants, current_participants, reward_points, is_mandatory, activity_status, cover_tag, description, created_at)
7. **活动学生报名记录** $R_7$：`activity_registration`(**reg_id [PK]**, *activity_id [FK $\to$ activity.activity_id]*, *student_id [FK $\to$ student.student_id]*, reg_status, apply_remark, registered_at, cancelled_at) —— 含复合候选码 `(activity_id, student_id) [UK]`
8. **活动考勤签到场次** $R_8$：`checkin_session`(**session_id [PK]**, *activity_id [FK $\to$ activity.activity_id]*, *creator_id [FK $\to$ committee_member.committee_id]*, session_title, checkin_code, valid_from, valid_until, checkin_method, session_status, created_at)
9. **学生签到考勤明细** $R_9$：`checkin_record`(**checkin_id [PK]**, *session_id [FK $\to$ checkin_session.session_id]*, *student_id [FK $\to$ student.student_id]*, attendance_status, checkin_time, points_awarded, operator_note) —— 含复合候选码 `(session_id, student_id) [UK]`
10. **活动复盘总结归档（1:1 从属表）** $R_{10}$：`activity_summary`(**summary_id [PK]**, *activity_id [UK, FK $\to$ activity.activity_id]*, *author_id [FK $\to$ committee_member.committee_id]*, actual_participants, attendance_rate, actual_expense, satisfaction_score, highlights, summary_content, attachment_name, published_at)
11. **阳光班费总账户（1:1 从属表）** $R_{11}$：`class_fund_account`(**account_id [PK]**, *class_id [UK, FK $\to$ class_info.class_id]*, *manager_id [FK $\to$ committee_member.committee_id]*, account_name, bank_or_channel, current_balance, total_income, total_expense, warning_threshold, updated_at)
12. **班费专项预算申报** $R_{12}$：`fund_budget`(**budget_id [PK]**, *account_id [FK $\to$ class_fund_account.account_id]*, *applicant_id [FK $\to$ committee_member.committee_id]*, *approver_id [FK $\to$ teacher.teacher_id]*, term_name, budget_title, budget_category, planned_amount, used_amount, budget_desc, approval_status, approval_comment, approved_at, created_at)
13. **班费统一收缴批次** $R_{13}$：`fee_collection_batch`(**batch_id [PK]**, *account_id [FK $\to$ class_fund_account.account_id]*, *creator_id [FK $\to$ committee_member.committee_id]*, batch_title, term_name, amount_per_student, total_target_count, paid_count, due_date, batch_status, created_at)
14. **学生班费缴纳明细（M:N 关联转换表）** $R_{14}$：`fee_payment`(**batch_id [PK, FK $\to$ fee_collection_batch.batch_id]**, **student_id [PK, FK $\to$ student.student_id]**, paid_amount, pay_status, pay_channel, paid_at, remark)
15. **班费支出报销申请单** $R_{15}$：`expense_claim`(**claim_id [PK]**, *budget_id [FK $\to$ fund_budget.budget_id]*, *applicant_id [FK $\to$ student.student_id]*, *auditor_teacher_id [FK $\to$ teacher.teacher_id]*, claim_no [UK], claim_title, claim_amount, invoice_no, vendor_name, expense_date, claim_reason, audit_status, audit_opinion, audited_at, created_at)
16. **班费收支不可篡改流水账** $R_{16}$：`fund_transaction`(**trans_id [PK]**, *account_id [FK $\to$ class_fund_account.account_id]*, trans_no [UK], trans_type, amount, balance_after, ref_type, ref_id, counterparty, summary, trans_time)
17. **分级通知与必读督办** $R_{17}$：`notice`(**notice_id [PK]**, *class_id [FK $\to$ class_info.class_id]*, *publisher_committee_id [FK $\to$ committee_member.committee_id]*, *publisher_teacher_id [FK $\to$ teacher.teacher_id]*, notice_level, category_tag, title, content, require_confirm, confirm_deadline, is_pinned, published_at)
18. **必读通知阅读回执（M:N 关联转换表）** $R_{18}$：`notice_read`(**notice_id [PK, FK $\to$ notice.notice_id]**, **student_id [PK, FK $\to$ student.student_id]**, read_time, confirm_remark, device_info)
19. **学生请假与销假工作流** $R_{19}$：`leave_request`(**leave_id [PK]**, *student_id [FK $\to$ student.student_id]*, *activity_id [FK $\to$ activity.activity_id]*, *reviewer_teacher_id [FK $\to$ teacher.teacher_id]*, leave_no [UK], leave_type, start_time, end_time, destination, emergency_contact, reason, proof_file_name, approval_status, review_comment, reviewed_at, report_back_time, created_at)
20. **评优评先民主投票项目** $R_{20}$：`award_poll`(**poll_id [PK]**, *class_id [FK $\to$ class_info.class_id]*, *creator_id [FK $\to$ committee_member.committee_id]*, *supervisor_teacher_id [FK $\to$ teacher.teacher_id]*, poll_title, term_name, poll_category, award_quota, max_votes_per_student, is_anonymous, description, start_time, end_time, poll_status)
21. **评优候选人风采与得票表** $R_{21}$：`award_candidate`(**candidate_id [PK]**, *poll_id [FK $\to$ award_poll.poll_id]*, *student_id [FK $\to$ student.student_id]*, milestone_count, honor_tags, achievement_statement, qualify_status, review_remark, vote_count, applied_at) —— 含复合候选码 `(poll_id, student_id) [UK]`
22. **评优民主投票选票明细** $R_{22}$：`award_vote`(**vote_id [PK]**, *candidate_id [FK $\to$ award_candidate.candidate_id]*, *voter_student_id [FK $\to$ student.student_id]*, voter_comment, voted_at) —— 含复合候选码 `(candidate_id, voter_student_id) [UK]`
23. **班级规章与喜报公告栏** $R_{23}$：`class_announcement`(**announcement_id [PK]**, *class_id [FK $\to$ class_info.class_id]*, *author_committee_id [FK $\to$ committee_member.committee_id]*, announcement_type, title, summary_excerpt, content, is_featured, view_count, published_at)
24. **防篡改 JSON CDC 审计哈希链** $R_{24}$：`sys_audit_change_log`(**audit_id [PK]**, table_name, record_pk, operation_type, actor_desc, changed_fields, old_row_json, new_row_json, prev_hash, entry_hash [UK], created_at)

> [!TIP]
> **PowerDesigner 逻辑模型矢量图插槽（图 3-1）**：提交 Word 终稿时，建议在此处插入由 `models/IEEE_Class_Affairs_Platform.ldm` 导出的 `.emf` 矢量图（24 个逻辑实体、46 条含 `RelationshipJoin` 的逻辑联系、0 重叠）。

---

### 3.2 严格的 `1NF → 2NF → 3NF → BCNF` 数学函数依赖分析与证明

设关系模式为 $R(U, F)$，其中 $U$ 为属性全集，$F$ 为定义在 $U$ 上的函数依赖集。设 $X, Y \subseteq U$：
- 若 $X \to U \in F^+$（$F^+$ 为 $F$ 的 Armstrong 公理闭包），则称 $X$ 为 $R$ 的**超码（Superkey）**；若 $X$ 的任意真子集 $X' \subsetneq X$ 均有 $X' \not\to U$，则称 $X$ 为**候选码（Candidate Key）**；包含在任一候选码中的属性称为**主属性（Prime Attribute）**，其余称为**非主属性（Non-prime Attribute）**。
- **2NF 定义**：$R \in 1\text{NF}$，且每一个非主属性 $A$ 都**完全函数依赖**于 $R$ 的任意候选码 $K$（即不存在 $K' \subsetneq K$ 使得 $K' \to A$）。
- **3NF 定义**：$R \in 1\text{NF}$，且对任意非平凡函数依赖 $X \to A \in F^+$（$A \notin X$），要么 $X$ 是超码，要么 $A$ 是主属性（等价于不存在非主属性对码的部分依赖与传递依赖）。
- **BCNF（Boyce-Codd Normal Form）定义**：$R \in 1\text{NF}$，且对 $F^+$ 中**任意**非平凡函数依赖 $X \to Y$（$Y \not\subseteq X$），决定因素 $X$ **必定是 $R$ 的超码**。

下面逐级对本系统 24 个关系模式进行严格证明：

#### 3.2.1 第一范式（1NF）原子性证明

在核心 23 个业务关系模式 $R_1 \sim R_{23}$ 中，所有属性的定义域（Domain）均为不可再分的基本标量数据类型（`INT`、`DECIMAL(10,2)`、`VARCHAR`、`CHAR(6)`、`DATETIME`、`DATE`、`ENUM`、`TEXT`），表内绝无嵌套子表、数组列或重复列组（Repeating Groups，如 `voter_1, voter_2, voter_3` 或 `paid_stu_list`）：
- 多值交互关系已全部行级化拆表（如学生报名记录拆分为 `activity_registration`，通知已读名单拆分为 `notice_read`，选票明细拆分为 `award_vote`）；
- 字典属性已提取为独立维表（如活动分类拆分为 `activity_category`）；
- `award_candidate.honor_tags` 仅作为竞选卡片的单一段落展示文本参与整段读写，不作为关系连接或原子筛选键使用；
- 第 24 个系统审计表 $R_{24}$ `sys_audit_change_log` 中的 `changed_fields`、`old_row_json` 与 `new_row_json` 采用 MySQL 8.0 原生 `JSON` 类型，用于以**不可变整块审计存证载荷（Immutable Forensic Payload）**形式参与 `SHA2(..., 256)` 密码学摘要运算，在关系代数层面作为单一原子值（Scalar Document Value）处理，不参与连接或子属性更新异常。

因此，**$\forall i \in \{1, 2, \dots, 24\}, R_i \in 1\text{NF}$ 恒成立**。

#### 3.2.2 第二范式（2NF）消除部分函数依赖严格证明

我们将 24 个关系模式按候选码结构划分为两类予以证明：

1. **第一类：所有候选码均为单属性的关系模式（共 18 个：$R_1 \sim R_6, R_8, R_{10} \sim R_{13}, R_{15} \sim R_{17}, R_{19} \sim R_{20}, R_{23}, R_{24}$）**
   对于任一单属性候选码 $K = \{k\}$，其非空真子集集合为 $\varnothing$。根据完全函数依赖定义，单属性码不可能存在局部真子集决定非主属性的情形。故该 18 个关系模式由 $1\text{NF}$ 直接推出满足 $2\text{NF}$。

2. **第二类：包含双属性联合主码或复合候选码的关系模式（共 6 个：$R_{14}, R_{18}$ 为双属性联合主码；$R_7, R_9, R_{21}, R_{22}$ 含单属性代理主码 + 双属性业务复合候选码）**
   - **针对联合主码表 $R_{18}$ `notice_read`**$(notice\_id, student\_id, read\_time, confirm\_remark, device\_info)$：
     唯一候选码为 $K = \{notice\_id, student\_id\}$，主属性集为 $\{notice\_id, student\_id\}$，非主属性集为 $U_{non} = \{read\_time, confirm\_remark, device\_info\}$。
     其函数依赖集为：
     $$F_{18} = \{ \{notice\_id, student\_id\} \to \{read\_time, confirm\_remark, device\_info\} \}$$
     计算真子集属性闭包：
     - $\{notice\_id\}^+_{F_{18}} = \{notice\_id\}$（仅凭通知 ID 无法确定某位具体同学在何时以何设备确认了何种回执附言，因为不同同学阅读时间与附言各异）；
     - $\{student\_id\}^+_{F_{18}} = \{student\_id\}$（仅凭学生 ID 无法确定其针对哪一条通知何时提交回执）。
     故 $\forall A \in U_{non}$，均有 $\{notice\_id\} \not\to A$ 且 $\{student\_id\} \not\to A$，即 $\{notice\_id, student\_id\} \xrightarrow{F} A$（完全函数依赖）。因此 $R_{18} \in 2\text{NF}$。
   - **针对联合主码表 $R_{14}$ `fee_payment`**$(batch\_id, student\_id, paid\_amount, pay\_status, pay\_channel, paid\_at, remark)$：
     唯一候选码为 $K = \{batch\_id, student\_id\}$，函数依赖集为：
     $$F_{14} = \{ \{batch\_id, student\_id\} \to \{paid\_amount, pay\_status, pay\_channel, paid\_at, remark\} \}$$
     注意一个极为关键的设计抉择：**本表绝不冗余存放 `batch_title`、`amount_per_student`（应缴标准）或 `real_name`（学生姓名）**！倘若将 `amount_per_student` 或 `batch_title` 放入 `fee_payment`，则会立即引入 $\{batch\_id\} \to amount\_per\_student$（因为同一批次应缴标准仅由批次决定，与学生无关），从而导致非主属性对联合码 $K$ 的**部分函数依赖**，退化回 $1\text{NF}$ 并引发修改异常；而本表中存放的 `paid_amount` 是该生实际已到账金额（未缴时为 `0.00`，缴清后为实收额），严格同时依赖 `batch_id` 与 `student_id`。经检验 $\{batch\_id\}^+ = \{batch\_id\}$，$\{student\_id\}^+ = \{student\_id\}$，故 $R_{14} \in 2\text{NF}$。
   - **针对含复合候选码的 $R_7$ (`activity_registration`)、$R_9$ (`checkin_record`)、$R_{21}$ (`award_candidate`)、$R_{22}$ (`award_vote`)**：
     以 $R_7$ 为例，存在两个候选码 $K_1 = \{reg\_id\}$ 与 $K_2 = \{activity\_id, student\_id\}$，两者等价互推：$K_1 \leftrightarrow K_2$。对于复合候选码 $K_2$ 的真子集 $\{activity\_id\}$ 与 $\{student\_id\}$，均无法单独决定 `reg_status`、`apply_remark`、`registered_at`、`cancelled_at` 或 `reg_id`。同理可证 $R_9, R_{21}, R_{22}$ 中任意非主属性对复合候选码均为完全函数依赖。

综上，**全库 24 个关系模式全部严格满足第二范式（$2\text{NF}$）**。

#### 3.2.3 第三范式（3NF）与 Boyce-Codd 范式（BCNF）严格证明

要证明关系模式达到 $3\text{NF}$ 乃至更强的 $\text{BCNF}$，核心在于证明：**不存在任何非主属性对码的传递函数依赖（Transitive Dependency），且所有非平凡函数依赖的左部（Determinant）皆为超码**。以下重点剖析本系统在逻辑建模中专门规避传递依赖的四处核心证明，并对多候选码模式执行 BCNF 完备核验：

1. **核心证明一：`expense_claim` ($R_{15}$) 不冗余 `account_id` 消除跨层级传递依赖**
   - 在阳光班费财务链路中，每张报销单挂靠一个专项预算（$claim\_id \to budget\_id$），每个专项预算归属一个班费总专户（$budget\_id \to account\_id$）。
   - **反例证伪**：假设在 `expense_claim` 表中同时存储 `budget_id` 与 `account_id`，则在该表内部成立：
     $$claim\_id \to budget\_id, \quad budget\_id \not\to claim\_id, \quad budget\_id \to account\_id$$
     由此导出非主属性 `account_id` 对主码 `claim_id` 的**传递函数依赖** $claim\_id \xrightarrow{\text{传递}} account\_id$，直接违反 $3\text{NF}$！
   - **规范化设计**：本系统在 $R_{15}$ 中仅保留外码 `budget_id`，剔除 `account_id`；同时因报销单业务单号 `claim_no` 与主键 `claim_id` 严格双射（$claim\_id \leftrightarrow claim\_no$），表内函数依赖集简化为：
     $$F_{15} = \{ claim\_id \to U_{15}, \quad claim\_no \to U_{15} \}$$
     其中仅有的两个决定因素 $\{claim\_id\}$ 与 $\{claim\_no\}$ 均为候选码（超码），故 **$R_{15} \in \text{BCNF}$**！

2. **核心证明二：`award_vote` ($R_{22}$) 不冗余 `poll_id` 消除选票归属传递依赖与一致性漏洞**
   - 在民主评优链路中，每张选票投给一名特定候选记录（$vote\_id \to candidate\_id$），而每条候选记录唯一归属一个评优项目（$candidate\_id \to poll\_id$）。
   - 若在 `award_vote` 中冗余 `poll_id` 列，不仅因 $vote\_id \to candidate\_id \to poll\_id$（且 $candidate\_id \not\to vote\_id$）违反 $3\text{NF}$，更在物理层留下致命隐患——攻击者或程序 Bug 可能插入一条“`poll_id = 1`（竞赛先锋推选），但 `candidate_id` 实际属于 `poll_id = 2`（班务标兵评议）”的逻辑悖论选票！
   - 剔除 `poll_id` 后，$R_{22}$ 的候选码为 $K_1 = \{vote\_id\}$ 与 $K_2 = \{candidate\_id, voter\_student\_id\}$，非平凡函数依赖集为：
     $$F_{22} = \{ \{vote\_id\} \to U_{22}, \quad \{candidate\_id, voter\_student\_id\} \to U_{22} \}$$
     每一个决定因素均为候选码，不仅 **100% 满足 $\text{BCNF}$**，而且从模式结构根源上保证了选票所属评选项目的绝对单值一致！

3. **核心证明三：`checkin_record` ($R_9$) 不冗余 `activity_id` 消除考勤场次传递依赖**
   - 同理，一场活动可设早晚多个签到场次，存在 $checkin\_id \to session\_id$ 且在 `checkin_session` 中 $session\_id \to activity\_id$（$session\_id \not\to checkin\_id$）。$R_9$ 仅保留外码 `session_id`，其候选码为 $K_1 = \{checkin\_id\}$ 与 $K_2 = \{session\_id, student\_id\}$，函数依赖集 $F_9 = \{ K_1 \to U_9, K_2 \to U_9 \}$ 左部全为候选码，严格满足 **$\text{BCNF}$**。

4. **核心证明四：多候选码关系模式的 $\text{BCNF}$ 区别检验（含 `student.mentor_teacher_id` 导师外键无传递依赖证明）**
   数据库理论中，满足 $3\text{NF}$ 但违反 $\text{BCNF}$ 的经典异常仅发生在**“存在两个相互重叠的复合候选码，且某个非超码属性决定了主属性”**的场景（例如经典教务反例 $(S, C, T)$ 中 $\{S, C\} \to T$ 且 $T \to C$）。
   核查本库全部具有多候选码的 15 张表（见表 3-1）及新增导师外键关系：
   - **导师外键无冗余**：`student` ($R_2$) 仅存储可空外键 `mentor_teacher_id` 与异动说明 `mentor_remark`，而导师姓名、职称与办公室均保留在 `teacher` ($R_3$) 中，彻底杜绝 $student\_id \to mentor\_teacher\_id \to mentor\_name$ 传递依赖；
   - 单属性双/三候选码表（如 `class_info`: $\{class\_id\} \leftrightarrow \{class\_code\}$；`student`: $\{student\_id\} \leftrightarrow \{student\_no\}$；`teacher`: $\{teacher\_id\} \leftrightarrow \{teacher\_no\}$；`committee_member`: $\{committee\_id\} \leftrightarrow \{student\_id\}$；`activity_category`: $\{category\_id\} \leftrightarrow \{category\_name\} \leftrightarrow \{category\_code\}$；`activity_summary`: $\{summary\_id\} \leftrightarrow \{activity\_id\}$；`class_fund_account`: $\{account\_id\} \leftrightarrow \{class\_id\}$；`expense_claim`: $\{claim\_id\} \leftrightarrow \{claim\_no\}$；`fund_transaction`: $\{trans\_id\} \leftrightarrow \{trans\_no\}$；`leave_request`: $\{leave\_id\} \leftrightarrow \{leave\_no\}$；`sys_audit_change_log`: $\{audit\_id\} \leftrightarrow \{entry\_hash\}$）：各候选码互不相交且均为单属性超码，绝无非超码决定主属性；
   - 代理主键 + 复合业务唯一键表（`activity_registration`、`checkin_record`、`award_candidate`、`award_vote`）：代理主键 `{id}` 与复合业务键 `{fk1, fk2}` 亦完全不相交（Disjoint Candidate Keys），且表内其余属性（如 `milestone_count`、`attendance_status`、`voter_comment`）均无法反向决定 `poll_id`、`student_id` 等主属性。

表 3-1 给出了全库 24 个基础关系模式的候选码、最小函数依赖集与范式等级核定总表：

| 关系编号与表名 | 全部候选码集合 (Candidate Keys) | 核心非平凡函数依赖左部特征 | 最高范式等级 |
| :--- | :--- | :--- | :---: |
| $R_1$ `class_info` | $\{class\_id\}$, $\{class\_code\}$ | 仅上述两候选码决定全表属性 | **BCNF** |
| $R_2$ `student` | $\{student\_id\}$, $\{student\_no\}$ | 学号与学生ID双射，仅存 `mentor_teacher_id` 外键，不冗余导师姓名/院系 | **BCNF** |
| $R_3$ `teacher` | $\{teacher\_id\}$, $\{teacher\_no\}$ | 教工号与教师ID双射，决定全部导师属性 | **BCNF** |
| $R_4$ `committee_member` | $\{committee\_id\}$, $\{student\_id\}$ | 1:1 唯一任职，不冗余学生姓名/电话（归于 `student`） | **BCNF** |
| $R_5$ `activity_category` | $\{category\_id\}$, $\{category\_name\}$, $\{category\_code\}$ | 三个单属性候选码等价互推 | **BCNF** |
| $R_6$ `activity` | $\{activity\_id\}$ | 单一候选码决定活动属性，分类名与班委名外键解耦 | **BCNF** |
| $R_7$ `activity_registration` | $\{reg\_id\}$, $\{activity\_id, student\_id\}$ | 两不相交候选码等价决定报名状态与时间戳 | **BCNF** |
| $R_8$ `checkin_session` | $\{session\_id\}$ | 单一候选码决定口令码、有效窗口与场次状态 | **BCNF** |
| $R_9$ `checkin_record` | $\{checkin\_id\}$, $\{session\_id, student\_id\}$ | 不冗余 `activity_id`，两候选码决定考勤与实发积分 | **BCNF** |
| $R_{10}$ `activity_summary` | $\{summary\_id\}$, $\{activity\_id\}$ | 1:1 复盘总结，两单属性候选码决定决算与满意度 | **BCNF** |
| $R_{11}$ `class_fund_account` | $\{account\_id\}$, $\{class\_id\}$ | 1:1 班级阳光专户，两单属性候选码决定专户属性 | **BCNF** |
| $R_{12}$ `fund_budget` | $\{budget\_id\}$ | 单一候选码决定预算额度、科目与审批状态 | **BCNF** |
| $R_{13}$ `fee_collection_batch` | $\{batch\_id\}$ | 单一候选码决定收缴批次标准与截止日 | **BCNF** |
| $R_{14}$ `fee_payment` | $\{batch\_id, student\_id\}$ | 双外码联合主码完全决定实收额、渠道与入账时间 | **BCNF** |
| $R_{15}$ `expense_claim` | $\{claim\_id\}$, $\{claim\_no\}$ | 不冗余 `account_id`，消除 `claim -> budget -> account` 传递依赖 | **BCNF** |
| $R_{16}$ `fund_transaction` | $\{trans\_id\}$, $\{trans\_no\}$ | 两单属性候选码决定发生额、快照结余与审计摘要 | **BCNF** |
| $R_{17}$ `notice` | $\{notice\_id\}$ | 单一候选码决定通知等级、标题正文与必读标志 | **BCNF** |
| $R_{18}$ `notice_read` | $\{notice\_id, student\_id\}$ | 双外码联合主码完全决定回执时间、附言与设备信息 | **BCNF** |
| $R_{19}$ `leave_request` | $\{leave\_id\}$, $\{leave\_no\}$ | 两单属性候选码决定请假起止、事由、审批与销假时间 | **BCNF** |
| $R_{20}$ `award_poll` | $\{poll\_id\}$ | 单一候选码决定差额名额、每人票数上限与时间窗 | **BCNF** |
| $R_{21}$ `award_candidate` | $\{candidate\_id\}$, $\{poll\_id, student\_id\}$ | 两不相交候选码决定实绩项数 `milestone_count`、陈述与资格状态 | **BCNF** |
| $R_{22}$ `award_vote` | $\{vote\_id\}$, $\{candidate\_id, voter\_student\_id\}$ | 不冗余 `poll_id`，两不相交候选码决定投票时间与评语 | **BCNF** |
| $R_{23}$ `class_announcement` | $\{announcement\_id\}$ | 单一候选码决定栏目、标题、Markdown 正文与置顶状态 | **BCNF** |
| $R_{24}$ `sys_audit_change_log` | $\{audit\_id\}$, $\{entry\_hash\}$ | 自增审计 ID 与唯一链式 SHA-256 摘要互推，决定源表名、前后 JSON 镜像与前驱哈希 | **BCNF** |

#### 3.2.4 跨表派生汇总字段的受控反规范化（Controlled Denormalization）工程权衡与强一致性证明

在严格审视单表内部函数依赖（均达 BCNF）的同时，严谨的数据库架构师必须进一步审视**跨关系模式的聚合派生依赖（Inter-Relational Derived Dependencies）**。本系统在物理模式中有意识地设计了 **6 组受控物化汇总字段**：
1. `activity.current_participants` $\equiv \left|\{ r \in \text{activity\_registration} \mid r.\text{activity\_id} = a.\text{activity\_id} \land r.\text{reg\_status} = \text{'REGISTERED'} \}\right|$
2. `class_fund_account.current_balance` $\equiv \text{total\_income} - \text{total\_expense}$
3. `fund_budget.used_amount` $\equiv \sum_{c \in \text{expense\_claim}, c.\text{budget\_id}=b.\text{budget\_id}, c.\text{audit\_status}=\text{'APPROVED'}} c.\text{claim\_amount}$
4. `fee_collection_batch.paid_count` $\equiv \left|\{ p \in \text{fee\_payment} \mid p.\text{batch\_id} = b.\text{batch\_id} \land p.\text{pay\_status} = \text{'PAID'} \}\right|$
5. `award_candidate.vote_count` $\equiv \left|\{ v \in \text{award\_vote} \mid v.\text{candidate\_id} = c.\text{candidate\_id} \}\right|$
6. `student.activity_points` $\equiv \sum_{k \in \text{checkin\_record}, k.\text{student\_id}=s.\text{student\_id}} k.\text{points\_awarded}$（叠加初始结转基数）

**为什么要引入这 6 组受控反规范化派生字段，且如何证明它们绝不会产生数据不一致异常？**

- **高并发锁粒度与查询性能权衡（Engineering Trade-off）**：
  - **读放大消除**：班级驾驶舱、活动大厅、阳光账本与实时评优排行榜的读写比高达 $50:1$ 以上。若每次展示活动列表或选票排行都对子表实时执行 `GROUP BY` 聚合计算，复杂度由 $O(1)$ 退化至 $O(N)$。
  - **并发防超卖锁升级规避（更为关键！）**：在 `sp_register_activity_safe` 防超卖场景下，若不持久化 `activity.current_participants` 而改用 `SELECT COUNT(*) FROM activity_registration WHERE activity_id = ? FOR UPDATE`，当活动尚有 `0` 人报名时，`activity_registration` 中不存在对应记录，InnoDB 的 `Next-Key Lock` 将被迫锁住索引间隙（Gap Lock），极易在高并发多活动同时抢报时引发跨活动**间隙锁死锁（Gap Lock Deadlock）**！反之，将计数器物化在父表 `activity` 行上，仅需 `SELECT ... FROM activity WHERE activity_id = ? FOR UPDATE` 施加精准的**主键聚簇索引单行记录锁（Record Lock）**，锁冲突半径降至理论最小值 `1 行`，并发吞吐量提升一个数量级。
- **基于“触发器 + 存储过程事务 + CHECK 约束”的强一致性数学不变量证明**：
  在 MySQL 8.0 InnoDB 引擎中，触发器（Trigger）与引发该触发器的宿主 DML 语句**天然运行在同一个原子数据库事务（Atomic Transaction）内**：
  1. 任何对子表（如 `activity_registration`、`expense_claim`、`award_vote`）的写入或状态跃迁，均由 `BEFORE` 触发器先行拦截越界请求，再由 `AFTER` 触发器在同一事务上下文内同步增量更新父表派生字段；若父表 `UPDATE` 违反表级 `CHECK` 约束（例如 `chk_act_curr_participants: current_participants <= max_participants` 或 `chk_budget_used_amt: used_amount <= planned_amount`），整个事务（含子表写入）100% 原子回滚；
  2. 在 RBAC 权限层（见 4.6 节），应用普通角色与班委/教师角色对派生列（如 `used_amount`、`vote_count`、`current_balance`）均无裸手工篡改入口，所有状态跃迁均收敛于受控内核路径。
  因此，在任意已提交事务状态 $S_t$ 下，上述 6 组跨表聚合恒等式始终作为**数据库全局不变量（Database Invariant）**严格成立，完美兼顾了 BCNF 的结构纯净性与 OLTP 高并发工程性能！

---

## 第 4 章 物理结构设计与数据库内核高级对象实现（Physical Design & MySQL 8.0 Kernel）

在逻辑模型通过规范化验证后，本项目面向 **MySQL 8.0.40（`class_affairs_db`）** 构建了物理数据模型（`models/IEEE_Class_Affairs_Platform.pdm`）及完整的五段式幂等物理与验收脚本：`database/01_schema_tables.sql`（24 张 BCNF 基表、46 条外键、41 条 `CHECK`、12 个复合/覆盖索引）、`database/02_views_triggers_procs.sql`（5 个显式列名视图、15 个触发器、5 个存储过程、3 个存储函数、1 个定时调度事件与 3 类原生 RBAC 角色）、`database/03_seed_realistic_data.sql`（`v11.0.0` 由 `scripts/generate_v10_seed.py` 确定性生成 **23,049 行** 跨多学期真实建制数据）、**`database/04_advanced_queries_showcase.sql`**（15 题 / 23 条高阶只读 SQL 验收演示脚本）以及 **`database/05_backup_recovery_and_rbac_demo.sql`**（双 1 持久化自检、嵌套 `SAVEPOINT` 灾难回滚与原生 RBAC 账号绑定演练脚本），并通过 `database/verify_db_integrity.py`（15/15 沙盒）与 `scripts/backup_restore_verify.py`（3/3 真实热备还原）执行 100% 自动化校验。

### 4.1 存储引擎、字符集选型、24 张物理表字典与数据溯源说明

#### 4.1.1 存储引擎、字符集与数值类型物理选型依据
1. **存储引擎统一选用 `InnoDB`**：全库强依赖 ACID 事务原子性、外键引用完整性（`FOREIGN KEY ... ON DELETE RESTRICT / CASCADE / SET NULL`）、聚簇索引主键加速以及 `SELECT ... FOR UPDATE` 行级排他锁（X-Lock），故 24 张物理表全部显式指定 `ENGINE=InnoDB`。
2. **字符集与排序规则选用 `utf8mb4` + `utf8mb4_0900_ai_ci`**：完整支持四字节 Unicode 字符（含生僻人名汉字、少数民族姓名间隔号 `·` 与科研符号），采用 MySQL 8.0 默认的 Unicode 9.0 高性能排序规则。
3. **金融与隐私零敏感精度设计**：所有班费余额、预算额度、报销金额、缴费金额一律采用精确十进制类型 `DECIMAL(10,2)`，出勤率采用 `DECIMAL(5,2)`，彻底杜绝 IEEE 754 `FLOAT/DOUBLE` 二进制浮点舍入误差导致的“一分钱对不上账”隐患；**全面剔除任何敏感个人学业成绩或分数排名列**，评优实绩项数 `milestone_count` 采用整数 `INT`（`CHECK 0..20`）；审计变更快照采用 MySQL 8.0 原生 `JSON` 类型与定长 `CHAR(64)` SHA-256 哈希链字段。

#### 4.1.2 全库 24 张物理表数据字典详表

以下按六大物理模块完整列出 `class_affairs_db` 全部 **24 张物理表（共 257 个字段、实测总计 23,049 行全部非空、46 条外键约束且 0 孤儿记录、41 条 `CHECK` 域完整性约束）** 的物理数据字典：

##### （一）组织架构、BDSC 导师制与角色权限域（表 1 $\sim$ 表 4）

**表 4-1 `class_info`（班级基础信息表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `class_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 班级自增代理主键（`1`: 2024级, `2`: 2025级, `3`: 2026级） |
| `class_code` | `VARCHAR(20)` | YES | — | `UK (uk_class_code)` | 班级唯一编码（`IEEE202401` / `IEEE202501` / `IEEE202601`） |
| `class_name` | `VARCHAR(100)` | YES | — | — | 班级官方全称（如 `2024级人工智能（IEEE荣誉班）`） |
| `grade_year` | `INT` | YES | — | `CHECK (2000..2100)` | 入学年级（`2024` / `2025` / `2026`） |
| `major_name` | `VARCHAR(100)` | YES | — | — | 所属专业名称（`人工智能（IEEE荣誉班）`） |
| `department_name` | `VARCHAR(100)` | YES | — | — | 所属学院与依托实验室名称 |
| `student_count` | `INT` | YES | `0` | `CHECK (>= 0)` | 班级在籍学生人数（`60` / `62` / `49`，合计 `171`） |
| `advisor_summary` | `VARCHAR(255)` | NO | `NULL` | — | 班主任、学业导师及专职辅导员（`陆承安`）概览 |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 班级建档时间 |

**表 4-2 `student`（学生学籍、导师配对与账户表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `student_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 学生自增主键（`1..171`） |
| `class_id` | `INT` | YES | — | `FK -> class_info(class_id)` | 所属班级 ID（`ON DELETE RESTRICT`） |
| `student_no` | `VARCHAR(20)` | YES | — | `UK (uk_student_no)` | 深圳大学真实 10 位学号登录账号（如 `2024150065` 许明川、`2024401016` 顾景行） |
| `real_name` | `VARCHAR(50)` | YES | — | — | 学生真实姓名 |
| `password_hash` | `VARCHAR(255)` | YES | — | — | 登录密码哈希值（支持 `pbkdf2_sha256$120000$<salt>$<digest>` PBKDF2-SHA256 加盐哈希并向后兼容 64 位 SHA-256 种子，RBAC 列级授权物理屏蔽） |
| `gender` | `ENUM('M','F')` | YES | — | — | 性别：`M` 男 / `F` 女 |
| `phone` | `VARCHAR(20)` | YES | — | — | 联系手机号码（虚拟脱敏测试号段） |
| `email` | `VARCHAR(100)` | YES | — | — | 深圳大学校园电子邮箱（`{学号}@mails.szu.edu.cn`） |
| `dorm_room` | `VARCHAR(50)` | YES | — | — | 宿舍楼栋与房间号（沧海社区春笛/夏筝/秋瑟/冬筑及文山湖乔木阁/乔林阁） |
| `political_status` | `VARCHAR(30)` | YES | `'共青团员'` | — | 政治面貌（中共党员/预备党员/共青团员/群众） |
| `activity_points` | `INT` | YES | `0` | `CHECK (>= 0)` | 累计第二课堂活动积分 |
| `account_status` | `ENUM('ACTIVE','SUSPENDED')` | YES | `'ACTIVE'` | — | 账户状态：`ACTIVE` 正常 / `SUSPENDED` 冻结 |
| `avatar_color` | `VARCHAR(20)` | YES | `'#1E40AF'` | — | 前端头像主题色 HEX |
| `mentor_teacher_id` | `INT` | NO | `NULL` | `FK -> teacher(teacher_id)` | 本科生学业导师 ID（`fk_student_mentor`，`ON DELETE SET NULL`，待分配可空） |
| `mentor_remark` | `VARCHAR(100)` | NO | `NULL` | — | 跨导师异动说明（如 `已换导师` / `导师离职` / `待分配导师`） |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 账户创建时间 |

**表 4-3 `teacher`（指导教师、专职辅导员与 BDSC 学业导师表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `teacher_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 教师自增主键（`1..58`） |
| `class_id` | `INT` | YES | — | `FK -> class_info(class_id)` | 主责班级 ID |
| `teacher_no` | `VARCHAR(20)` | YES | — | `UK (uk_teacher_no)` | 教工号唯一登录账号（如辅导员 `T2024001`、执行班主任 `T2016001`） |
| `real_name` | `VARCHAR(50)` | YES | — | — | 教师真实姓名（如 `陆承安`、`方致远`、`韩修远`、`程砚秋` 等 58 人） |
| `password_hash` | `VARCHAR(255)` | YES | — | — | 登录密码哈希值（支持 `pbkdf2_sha256$120000$<salt>$<digest>` PBKDF2-SHA256 加盐哈希并向后兼容 64 位 SHA-256 种子，RBAC 列级授权物理屏蔽） |
| `role_type` | `ENUM('HEAD_TEACHER','COUNSELOR','ACADEMIC_ADVISOR')` | YES | — | — | 班主任（4 人：方致远、宋景明、韩修远、苏婉清）/ 专职辅导员（1 人：陆承安）/ 专任学业导师（53 人） |
| `title_name` | `VARCHAR(60)` | YES | — | — | 专业技术职称与学术头衔 |
| `phone` | `VARCHAR(20)` | YES | — | — | 办公联系电话（由实验室公开总机派生的虚拟分机） |
| `email` | `VARCHAR(100)` | YES | — | — | 教师深圳大学官方邮箱 |
| `office_room` | `VARCHAR(80)` | YES | — | — | 办公楼宇与房间号（如沧海校区致真楼 1002 / 10 楼、粤海校区汇研楼 810/820） |
| `research_area` | `VARCHAR(200)` | NO | `NULL` | — | 所属研究中心/研究所与研究方向说明 |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 档案创建时间 |

**表 4-4 `committee_member`（班委任职与权限分工表 — 与 `student` 1:1）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `committee_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 班委任职主键 |
| `student_id` | `INT` | YES | — | `UK, FK -> student(student_id)` | 1:1 唯一关联在籍学生 ID |
| `position_name` | `VARCHAR(50)` | YES | — | — | 班委职务名称（班长/生活委员/学习委员等） |
| `perm_scope` | `ENUM('ALL','FINANCE','ACTIVITY','ACADEMIC','PUBLICITY')` | YES | — | — | 班务管理权限域枚举 |
| `term_name` | `VARCHAR(40)` | YES | — | — | 任职届次/学年学期 |
| `appointed_date` | `DATE` | YES | — | — | 民主选举正式任命日期 |
| `duty_desc` | `VARCHAR(255)` | YES | — | — | 岗位核心职责说明 |
| `is_active` | `TINYINT(1)` | YES | `1` | `CHECK (IN (0,1))` | 在任状态：`1` 在任 / `0` 已卸任 |

##### （二）第二课堂活动、抢报、口令签到与复盘归档域（表 5 $\sim$ 表 10）

**表 4-5 `activity_category`（班级活动分类字典表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `category_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 活动分类主键 |
| `category_name` | `VARCHAR(50)` | YES | — | `UK (uk_act_category_name)` | 分类中文名称 |
| `category_code` | `VARCHAR(30)` | YES | — | `UK (uk_act_category_code)` | 分类英文唯一编码 |
| `default_points` | `INT` | YES | `2` | `CHECK (>= 0)` | 该类活动默认奖励积分 |
| `badge_color` | `VARCHAR(20)` | YES | `'#2563EB'` | — | 前端分类徽章配色 HEX |
| `sort_order` | `INT` | YES | `1` | — | 展示排序优先级 |

**表 4-6 `activity`（班级活动主信息表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `activity_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 活动主键 ID |
| `class_id` | `INT` | YES | — | `FK -> class_info(class_id)` | 所属班级 ID |
| `category_id` | `INT` | YES | — | `FK -> activity_category(category_id)` | 所属活动分类 ID |
| `publisher_id` | `INT` | YES | — | `FK -> committee_member(committee_id)` | 发布组织班委 ID |
| `budget_id` | `INT` | NO | `NULL` | `FK -> fund_budget(budget_id)` | 关联专项班费预算 ID（零经费可空） |
| `title` | `VARCHAR(120)` | YES | — | — | 活动正式主标题 |
| `subtitle` | `VARCHAR(200)` | NO | `NULL` | — | 活动副标题或亮点提要 |
| `location` | `VARCHAR(150)` | YES | — | — | 举办具体地点 |
| `start_time` | `DATETIME` | YES | — | — | 活动开始时间 |
| `end_time` | `DATETIME` | YES | — | `CHECK (end_time > start_time)` | 活动结束时间 |
| `reg_deadline` | `DATETIME` | YES | — | — | 报名截止时间 |
| `max_participants` | `INT` | YES | — | `CHECK (> 0)` | 最大允许报名名额上限 |
| `current_participants` | `INT` | YES | `0` | `CHECK (0 .. max_participants)` | 当前有效已报名人数（触发器强一致维护） |
| `reward_points` | `INT` | YES | `2` | `CHECK (>= 0)` | 全程参与可获第二课堂积分 |
| `is_mandatory` | `TINYINT(1)` | YES | `0` | `CHECK (IN (0,1))` | `1` 全员必修 / `0` 自主选修 |
| `activity_status` | `ENUM('OPEN','FULL','ENDED','CANCELLED')` | YES | `'OPEN'` | — | 开放报名 / 名额已满 / 已结算结束 / 已取消 |
| `cover_tag` | `VARCHAR(40)` | NO | `NULL` | — | 前端卡片角标 |
| `description` | `TEXT` | YES | — | — | 活动详细策划方案与议程 |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 活动发布时间 |

**表 4-7 `activity_registration`（班级活动学生报名记录表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `reg_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 报名记录主键 ID |
| `activity_id` | `INT` | YES | — | `UK1, FK -> activity(activity_id)` | 所报活动 ID（`ON DELETE CASCADE`） |
| `student_id` | `INT` | YES | — | `UK2, FK -> student(student_id)` | 报名学生 ID（联合唯一 `uk_act_stu`） |
| `reg_status` | `ENUM('REGISTERED','CANCELLED')` | YES | `'REGISTERED'` | — | 有效报名 / 已取消退报 |
| `apply_remark` | `VARCHAR(200)` | NO | `NULL` | — | 报名附言（如参访证件确认、分组意向） |
| `registered_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 报名提交时间 |
| `cancelled_at` | `DATETIME` | NO | `NULL` | — | 取消退报时间 |

**表 4-8 `checkin_session`（活动考勤签到场次表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `session_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 签到场次主键 ID |
| `activity_id` | `INT` | YES | — | `FK -> activity(activity_id)` | 关联活动 ID（`ON DELETE CASCADE`） |
| `creator_id` | `INT` | YES | — | `FK -> committee_member(committee_id)` | 开启场次的班委 ID |
| `session_title` | `VARCHAR(100)` | YES | — | — | 签到场次名称 |
| `checkin_code` | `CHAR(6)` | YES | — | — | 定长 6 位现场核验口令码（如 `882026`） |
| `valid_from` | `DATETIME` | YES | — | — | 签到通道开启时间 |
| `valid_until` | `DATETIME` | YES | — | `CHECK (valid_until > valid_from)` | 签到通道截止时间 |
| `checkin_method` | `ENUM('CODE','QR','MANUAL')` | YES | `'CODE'` | — | 数字口令 / 动态二维码 / 人工点名 |
| `session_status` | `ENUM('ACTIVE','SETTLED')` | YES | `'ACTIVE'` | — | `ACTIVE` 进行中 / `SETTLED` 已结算锁死 |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 场次创建时间 |

**表 4-9 `checkin_record`（活动签到与考勤结果明细表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `checkin_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 考勤明细主键 ID |
| `session_id` | `INT` | YES | — | `UK1, FK -> checkin_session(session_id)` | 所属签到场次 ID |
| `student_id` | `INT` | YES | — | `UK2, FK -> student(student_id)` | 考勤学生 ID（联合唯一 `uk_sess_stu`） |
| `attendance_status` | `ENUM('PRESENT','LATE','LEAVE','ABSENT')` | YES | — | — | 正常出席 / 迟到 / 获批请假免签 / 无故缺勤 |
| `checkin_time` | `DATETIME` | NO | `NULL` | — | 实际签到打卡时间（请假/缺勤为空） |
| `points_awarded` | `INT` | YES | `0` | `CHECK (>= 0)` | 考勤结算实际发放积分 |
| `operator_note` | `VARCHAR(200)` | NO | `NULL` | — | 核验备注（如自动联动公假单号说明） |

**表 4-10 `activity_summary`（班级活动复盘总结归档表 — 与 `activity` 1:1）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `summary_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 活动总结主键 ID |
| `activity_id` | `INT` | YES | — | `UK, FK -> activity(activity_id)` | 1:1 唯一关联活动 ID |
| `author_id` | `INT` | YES | — | `FK -> committee_member(committee_id)` | 执笔撰写总结班委 ID |
| `actual_participants` | `INT` | YES | — | `CHECK (>= 0)` | 实际到场出席总人数 |
| `attendance_rate` | `DECIMAL(5,2)` | YES | — | `CHECK (0.00 .. 100.00)` | 实际出勤率百分比 |
| `actual_expense` | `DECIMAL(10,2)` | YES | `0.00` | `CHECK (>= 0.00)` | 本活动实际决算支出金额（元） |
| `satisfaction_score` | `DECIMAL(3,1)` | YES | — | `CHECK (0.0 .. 5.0)` | 参与同学匿名满意度均分（5 分制） |
| `highlights` | `VARCHAR(255)` | YES | — | — | 活动成果与核心亮点摘要 |
| `summary_content` | `TEXT` | YES | — | — | 完整复盘纪要正文 |
| `attachment_name` | `VARCHAR(150)` | NO | `NULL` | — | 归档图文材料包文件名称 |
| `published_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 总结归档发布时间 |

##### （三）阳光班费专户、专项预算、统一收缴、报销与流水域（表 11 $\sim$ 表 16）

**表 4-11 `class_fund_account`（班级阳光账本总账户表 — 与 `class_info` 1:1）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `account_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 班费总账主键 ID |
| `class_id` | `INT` | YES | — | `UK, FK -> class_info(class_id)` | 1:1 唯一所属班级 ID |
| `manager_id` | `INT` | YES | — | `FK -> committee_member(committee_id)` | 专户主管班委 ID（生活委员） |
| `account_name` | `VARCHAR(100)` | YES | — | — | 阳光班费专户名称 |
| `bank_or_channel` | `VARCHAR(100)` | YES | — | — | 资金托管渠道说明（如支付宝班级小荷包双签专户） |
| `current_balance` | `DECIMAL(10,2)` | YES | `0.00` | `CHECK (>= 0.00)` | 当前实时可用余额（元） |
| `total_income` | `DECIMAL(10,2)` | YES | `0.00` | `CHECK (>= 0.00)` | 累计总收入（含期初结转与班费收缴，元） |
| `total_expense` | `DECIMAL(10,2)` | YES | `0.00` | `CHECK (>= 0.00)` | 累计总支出（已核销报销单总额，元） |
| `warning_threshold` | `DECIMAL(10,2)` | YES | `300.00` | `CHECK (>= 0.00)` | 账户余额低水位预警阈值（元） |
| `updated_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | `ON UPDATE` | 账户余额最后变动时间 |

**表 4-12 `fund_budget`（班费专项预算申报与执行表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `budget_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 专项预算主键 ID |
| `account_id` | `INT` | YES | — | `FK -> class_fund_account(account_id)` | 关联班费总账户 ID |
| `applicant_id` | `INT` | YES | — | `FK -> committee_member(committee_id)` | 预算编制申报班委 ID |
| `approver_id` | `INT` | NO | `NULL` | `FK -> teacher(teacher_id)` | 审批指导教师 ID（待审为空） |
| `term_name` | `VARCHAR(40)` | YES | — | — | 所属学年学期 |
| `budget_title` | `VARCHAR(120)` | YES | — | — | 专项预算项目标题 |
| `budget_category` | `VARCHAR(50)` | YES | — | — | 预算科目类别 |
| `planned_amount` | `DECIMAL(10,2)` | YES | — | `CHECK (> 0.00)` | 核定专项预算总额度（元） |
| `used_amount` | `DECIMAL(10,2)` | YES | `0.00` | `CHECK (0.00 .. planned_amount)` | 累计已核销报销额度（元） |
| `budget_desc` | `TEXT` | YES | — | — | 预算编制依据与测算明细 |
| `approval_status` | `ENUM('PENDING','APPROVED','REJECTED')` | YES | `'PENDING'` | — | 预算审批三态 |
| `approval_comment` | `VARCHAR(255)` | NO | `NULL` | — | 指导教师审批意见 |
| `approved_at` | `DATETIME` | NO | `NULL` | — | 预算审批时间 |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 申报创建时间 |

**表 4-13 `fee_collection_batch`（班费统一收缴批次表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `batch_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 收缴批次主键 ID |
| `account_id` | `INT` | YES | — | `FK -> class_fund_account(account_id)` | 入账班费专户 ID |
| `creator_id` | `INT` | YES | — | `FK -> committee_member(committee_id)` | 发起收缴班委 ID |
| `batch_title` | `VARCHAR(120)` | YES | — | — | 收缴批次标题 |
| `term_name` | `VARCHAR(40)` | YES | — | — | 所属学年学期 |
| `amount_per_student` | `DECIMAL(10,2)` | YES | — | `CHECK (> 0.00)` | 人均应缴标准（元） |
| `total_target_count` | `INT` | YES | — | `CHECK (> 0)` | 全班应缴总人数 |
| `paid_count` | `INT` | YES | `0` | `CHECK (0 .. total_target_count)` | 当前已确认缴清人数 |
| `due_date` | `DATE` | YES | — | — | 班费缴纳截止日期 |
| `batch_status` | `ENUM('COLLECTING','CLOSED')` | YES | `'COLLECTING'` | — | 收缴进行中 / 已全员结清关闭 |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 批次发起时间 |

**表 4-14 `fee_payment`（学生班费缴纳状态与回执明细表 — M:N 关联表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `batch_id` | `INT` | YES | — | `PK1, FK -> fee_collection_batch(batch_id)` | 所属收缴批次 ID |
| `student_id` | `INT` | YES | — | `PK2, FK -> student(student_id)` | 应缴学生 ID（联合主键） |
| `paid_amount` | `DECIMAL(10,2)` | YES | `0.00` | `CHECK (>= 0.00)` | 实际到账金额（元） |
| `pay_status` | `ENUM('UNPAID','PAID')` | YES | `'UNPAID'` | — | 待缴纳 / 已缴清入账 |
| `pay_channel` | `VARCHAR(30)` | NO | `NULL` | — | 缴费渠道 |
| `paid_at` | `DATETIME` | NO | `NULL` | — | 生活委员核验入账时间 |
| `remark` | `VARCHAR(200)` | NO | `NULL` | — | 缴费凭证或备注说明 |

**表 4-15 `expense_claim`（班费支出报销申请与审批单表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `claim_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 报销申请单主键 ID |
| `budget_id` | `INT` | YES | — | `FK -> fund_budget(budget_id)` | 所挂靠专项预算 ID |
| `applicant_id` | `INT` | YES | — | `FK -> student(student_id)` | 经办报销申请学生 ID |
| `auditor_teacher_id` | `INT` | NO | `NULL` | `FK -> teacher(teacher_id)` | 财务终审指导教师 ID |
| `claim_no` | `VARCHAR(30)` | YES | — | `UK (uk_expense_claim_no)` | 唯一报销单编号（如 `CLM2026120601`） |
| `claim_title` | `VARCHAR(120)` | YES | — | — | 报销事项标题 |
| `claim_amount` | `DECIMAL(10,2)` | YES | — | `CHECK (> 0.00)` | 申请报销金额（元） |
| `invoice_no` | `VARCHAR(60)` | YES | — | — | 税务电子发票号码或凭证号 |
| `vendor_name` | `VARCHAR(120)` | YES | — | — | 开票商户/收款单位全称 |
| `expense_date` | `DATE` | YES | — | — | 实际采购消费发生日期 |
| `claim_reason` | `TEXT` | YES | — | — | 采购物资清单与用途说明 |
| `audit_status` | `ENUM('PENDING','APPROVED','REJECTED')` | YES | `'PENDING'` | — | 待导师审批 / 已批准核销 / 已驳回 |
| `audit_opinion` | `VARCHAR(255)` | NO | `NULL` | — | 审批教师签署意见 |
| `audited_at` | `DATETIME` | NO | `NULL` | — | 完成审批时间 |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 报销单提交时间 |

**表 4-16 `fund_transaction`（阳光班费收支不可篡改审计流水表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `trans_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 资金流水主键 ID |
| `account_id` | `INT` | YES | — | `FK -> class_fund_account(account_id)` | 所属班费总账 ID |
| `trans_no` | `VARCHAR(40)` | YES | — | `UK (uk_fund_trans_no)` | 交易流水唯一审计单号（如 `TRX-OPEN-...` / `TRX-INC-...` / `TRX-EXP-...`） |
| `trans_type` | `ENUM('INCOME','EXPENSE')` | YES | — | — | 收入入账 / 支出核销 |
| `amount` | `DECIMAL(10,2)` | YES | — | `CHECK (> 0.00)` | 本次发生额（元，恒正） |
| `balance_after` | `DECIMAL(10,2)` | YES | — | `CHECK (>= 0.00)` | 交易入账后专户实时结余快照（元） |
| `ref_type` | `ENUM('OPENING','FEE_PAYMENT','EXPENSE_CLAIM')` | YES | — | — | 源凭证类型：期初结转 / 班费收缴 / 报销核销 |
| `ref_id` | `INT` | YES | — | — | 关联源业务主键 ID |
| `counterparty` | `VARCHAR(100)` | YES | — | — | 交易对手方（缴费学子或开票商户名） |
| `summary` | `VARCHAR(255)` | YES | — | — | 资金流水审计摘要 |
| `trans_time` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 记账时间戳（触发器锁定严禁修改/删除） |

##### （四）日常班级治理域：分级通知、请假销假、民主评优与班级公告（表 17 $\sim$ 表 23）

**表 4-17 `notice`（班级分级通知与必读督办主表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `notice_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 通知主键 ID |
| `class_id` | `INT` | YES | — | `FK -> class_info(class_id)` | 所属班级 ID |
| `publisher_committee_id` | `INT` | NO | `NULL` | `FK -> committee_member(committee_id)` | 发布班委 ID（与发布教师二选一非空 `CHECK`） |
| `publisher_teacher_id` | `INT` | NO | `NULL` | `FK -> teacher(teacher_id)` | 发布教师 ID |
| `notice_level` | `ENUM('NORMAL','IMPORTANT','URGENT')` | YES | `'NORMAL'` | — | 常规通知 / 重要事项 / 紧急督办 |
| `category_tag` | `VARCHAR(40)` | YES | — | — | 业务标签（教务学业/奖助评优/安全提醒等） |
| `title` | `VARCHAR(150)` | YES | — | — | 通知标题 |
| `content` | `TEXT` | YES | — | — | 通知详细正文 |
| `require_confirm` | `TINYINT(1)` | YES | `1` | `CHECK (IN (0,1))` | 是否开启必读确认回执 |
| `confirm_deadline` | `DATETIME` | NO | `NULL` | — | 必读确认截止时间 |
| `is_pinned` | `TINYINT(1)` | YES | `0` | `CHECK (IN (0,1))` | 是否置顶展示 |
| `published_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 发布时间 |

**表 4-18 `notice_read`（学生必读通知回执确认记录表 — M:N 关联表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `notice_id` | `INT` | YES | — | `PK1, FK -> notice(notice_id)` | 关联通知 ID（`ON DELETE CASCADE`） |
| `student_id` | `INT` | YES | — | `PK2, FK -> student(student_id)` | 确认已读学生 ID（联合主键） |
| `read_time` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 回执确认时间 |
| `confirm_remark` | `VARCHAR(150)` | NO | `NULL` | — | 学生回执附言 |
| `device_info` | `VARCHAR(80)` | NO | `NULL` | — | 客户端环境标识 |

**表 4-19 `leave_request`（学生请假审批与返校销假工作流表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `leave_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 请假单主键 ID |
| `student_id` | `INT` | YES | — | `FK -> student(student_id)` | 请假申请人学生 ID |
| `activity_id` | `INT` | NO | `NULL` | `FK -> activity(activity_id)` | 可选关联免签班级活动 ID |
| `reviewer_teacher_id` | `INT` | NO | `NULL` | `FK -> teacher(teacher_id)` | 审批导师/辅导员 ID |
| `leave_no` | `VARCHAR(30)` | YES | — | `UK (uk_leave_req_no)` | 请假单唯一编号（如 `LV2026120501`） |
| `leave_type` | `ENUM('SICK','PERSONAL','COMPETITION')` | YES | — | — | 病假 / 事假 / 学科竞赛与科研公假 |
| `start_time` | `DATETIME` | YES | — | — | 请假开始时间 |
| `end_time` | `DATETIME` | YES | — | `CHECK (end_time > start_time)` | 请假结束时间 |
| `destination` | `VARCHAR(100)` | YES | — | — | 请假期间去向地点 |
| `emergency_contact` | `VARCHAR(60)` | YES | — | — | 紧急联系人及电话 |
| `reason` | `TEXT` | YES | — | — | 详细请假事由 |
| `proof_file_name` | `VARCHAR(150)` | NO | `NULL` | — | 佐证材料附件名称 |
| `approval_status` | `ENUM('PENDING','APPROVED','REJECTED','REPORTED_BACK')` | YES | `'PENDING'` | — | 待审批 / 已批准 / 已驳回 / 已返校销假 |
| `review_comment` | `VARCHAR(255)` | NO | `NULL` | — | 审批教师批注意见 |
| `reviewed_at` | `DATETIME` | NO | `NULL` | — | 教师审批时间 |
| `report_back_time` | `DATETIME` | NO | `NULL` | — | 返校销假打卡时间 |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 申请提交时间 |

**表 4-20 `award_poll`（班级评优评先民主投票项目表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `poll_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 评优投票项目主键 ID |
| `class_id` | `INT` | YES | — | `FK -> class_info(class_id)` | 所属班级 ID |
| `creator_id` | `INT` | YES | — | `FK -> committee_member(committee_id)` | 组织发起班委 ID |
| `supervisor_teacher_id` | `INT` | NO | `NULL` | `FK -> teacher(teacher_id)` | 全程监督指导教师 ID |
| `poll_title` | `VARCHAR(120)` | YES | — | — | 评优项目名称 |
| `term_name` | `VARCHAR(40)` | YES | — | — | 所属学年学期 |
| `poll_category` | `VARCHAR(50)` | YES | — | — | 奖项类别 |
| `award_quota` | `INT` | YES | — | `CHECK (> 0)` | 差额推荐当选名额数 |
| `max_votes_per_student` | `INT` | YES | — | `CHECK (> 0)` | 每名本班学生最多可投票数上限 |
| `is_anonymous` | `TINYINT(1)` | YES | `1` | `CHECK (IN (0,1))` | 无记名投票标志 |
| `description` | `TEXT` | YES | — | — | 评选标准与差额规则说明 |
| `start_time` | `DATETIME` | YES | — | — | 投票通道开启时间 |
| `end_time` | `DATETIME` | YES | — | `CHECK (end_time > start_time)` | 投票通道截止时间 |
| `poll_status` | `ENUM('UPCOMING','VOTING','ENDED')` | YES | `'VOTING'` | — | 即将启动 / 投票进行中 / 已公示归档 |

**表 4-21 `award_candidate`（评优候选人风采申报与实时得票表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `candidate_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 候选人记录主键 ID |
| `poll_id` | `INT` | YES | — | `UK1, FK -> award_poll(poll_id)` | 所属评优项目 ID（`ON DELETE CASCADE`） |
| `student_id` | `INT` | YES | — | `UK2, FK -> student(student_id)` | 参评候选学生 ID（联合唯一 `uk_poll_stu`） |
| `milestone_count` | `INT` | YES | `3` | `CHECK (0 .. 20)` | 代表性科研竞赛与班务服务实绩项数（**零敏感成绩隐私设计**） |
| `honor_tags` | `VARCHAR(200)` | YES | — | — | 代表性竞赛科研与社工荣誉标签 |
| `achievement_statement` | `TEXT` | YES | — | — | 个人竞选陈述与主要先进事迹 |
| `qualify_status` | `ENUM('PENDING','QUALIFIED','REJECTED')` | YES | `'PENDING'` | — | 导师资格审查三态 |
| `review_remark` | `VARCHAR(200)` | NO | `NULL` | — | 资格审查意见 |
| `vote_count` | `INT` | YES | `0` | `CHECK (>= 0)` | 当前累计有效得票数（触发器维护） |
| `applied_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 申报提交时间 |

**表 4-22 `award_vote`（评优民主投票选票记录表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `vote_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 选票明细主键 ID |
| `candidate_id` | `INT` | YES | — | `UK1, FK -> award_candidate(candidate_id)` | 所支持候选人记录 ID |
| `voter_student_id` | `INT` | YES | — | `UK2, FK -> student(student_id)` | 投票学生 ID（防刷唯一 `uk_cand_voter`，前端匿名） |
| `voter_comment` | `VARCHAR(200)` | NO | `NULL` | — | 匿名民主评议推荐语 |
| `voted_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 投票提交时间 |

**表 4-23 `class_announcement`（班级章程制度、荣誉喜报与工作公示专栏表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `announcement_id` | `INT` | YES | `AUTO_INCREMENT` | `PK` | 班级公告主键 ID |
| `class_id` | `INT` | YES | — | `FK -> class_info(class_id)` | 所属班级 ID |
| `author_committee_id` | `INT` | YES | — | `FK -> committee_member(committee_id)` | 撰稿发布班委 ID |
| `announcement_type` | `ENUM('RULE','HONOR','PUBLICITY','SUMMARY_BULLETIN')` | YES | — | — | 章程制度 / 竞赛喜报 / 评优财务公示 / 工作简报 |
| `title` | `VARCHAR(150)` | YES | — | — | 公告正式标题 |
| `summary_excerpt` | `VARCHAR(300)` | YES | — | — | 卡片导读摘要 |
| `content` | `TEXT` | YES | — | — | Markdown 正文内容 |
| `is_featured` | `TINYINT(1)` | YES | `0` | `CHECK (IN (0,1))` | 是否精选头条展示 |
| `view_count` | `INT` | YES | `0` | `CHECK (>= 0)` | 累计阅读浏览次数 |
| `published_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | — | 发布时间 |

##### （六）系统治理与防篡改 JSON CDC 审计哈希链域（表 24）

**表 4-24 `sys_audit_change_log`（防篡改 JSON CDC 变更数据捕获审计哈希链表）**

| 列名 | 数据类型 | 非空 | 默认值 | 约束标识 | 字段物理与业务说明 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `audit_id` | `BIGINT UNSIGNED` | YES | `AUTO_INCREMENT` | `PK` | CDC 审计日志自增主键 ID（严格单调递增定序） |
| `table_name` | `VARCHAR(64)` | YES | — | `IDX1 (idx_cdc_table_time)` | 被捕获变更的源业务表名（`fund_budget`/`expense_claim`/`leave_request`/`award_candidate`） |
| `record_pk` | `VARCHAR(64)` | YES | — | — | 被捕获业务记录的主键值（字符串化存储以兼容通用实体） |
| `operation_type` | `ENUM('INSERT','UPDATE','DELETE')` | YES | — | — | DML 操作类型枚举 |
| `actor_desc` | `VARCHAR(100)` | YES | `'SYSTEM'` | — | 操作责任人及角色描述（如 `陆承安（财务终审教师）`、`方致远（指导教师）`） |
| `changed_fields` | `JSON` | YES | — | — | 本次变更实际发生差异的字段名 JSON 数组 |
| `old_row_json` | `JSON` | NO | `NULL` | — | 变更前关键业务字段快照镜像（JSON 对象） |
| `new_row_json` | `JSON` | YES | — | — | 变更后关键业务字段快照镜像（JSON 对象，参与哈希计算） |
| `prev_hash` | `CHAR(64)` | YES | — | — | 上一条审计日志的 64 位 SHA-256 摘要（创世首条为 64 个 `'0'`） |
| `entry_hash` | `CHAR(64)` | YES | — | `UK (uk_cdc_entry_hash)` | 当前条目防篡改 SHA-256 链式摘要，唯一索引防重放 |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` | `IDX2 (idx_cdc_table_time DESC)` | 审计事件捕获时间戳 |

> [!IMPORTANT]
> **SHA-256 区块链式防篡改审计机制与双引擎验真闭环**：
> 1. **链式哈希密码学公式**：每一条 CDC 审计记录均将前驱摘要 `prev_hash` 与本次核心变更载荷拼接后执行 MySQL 原生 `SHA2(..., 256)` 摘要，形成首尾相扣的防篡改链：
>    $$H_n = \text{SHA256}\Big(H_{n-1} \,\|\, \text{'|'} \,\|\, \text{table\_name}_n \,\|\, \text{'|'} \,\|\, \text{record\_pk}_n \,\|\, \text{'|'} \,\|\, \text{operation\_type}_n \,\|\, \text{'|'} \,\|\, \text{CAST}(\text{new\_row\_json}_n \text{ AS CHAR})\Big)$$
>    其中创世首条审计记录满足 $H_0 = \underbrace{\text{00}\cdots\text{00}}_{64\text{位}}$。任意历史记录（如报销金额、预算额度或审批状态）即使被特权账户绕过应用层直接改写 1 个字节，其 `entry_hash` 都会产生密码学雪崩失配，并引发下游全部节点 `prev_hash` 连续断链。
> 2. **529 条跨越三届多学期的连续审计链**：`03_seed_realistic_data.sql`（`v11.0.0`）全量预置了覆盖 2024、2025、2026 三届荣誉班的 **529 条连续无断点 CDC 哈希链记录**（创世节点 `#1` 摘要 `7c9afb8bd1ac9939...` 至链尾 `#529` 摘要 `02c3fc8ecb0b8279...`，涵盖 **42 条预算、156 条报销、187 条请假与 144 条评优** 状态跃迁）。同时，`database/04_advanced_queries_showcase.sql` 的 `Q11` 实现了纯 SQL 单语句 `LAG(entry_hash) OVER (ORDER BY audit_id) + SHA2(..., 256)` 529/529 全链零断点自检。
> 3. **双引擎验真 + 零数据库污染篡改演示**：写入端由 MySQL 8.0 内核触发器加行锁计算 `SHA2(..., 256)` 落链；校验端由 `GET /api/kernel/cdc-audit` 读取全表并在 Python 侧采用标准库 `hashlib.sha256` 执行独立**双引擎逐行交叉验真**（核验 `prev_link_ok` 与 `hash_match_ok`，同步接入财务页 `LedgerAuditVerifyModal.vue` 可信验真弹窗）。更进一步，`POST /api/kernel/cdc-tamper-demo` 提供了**零数据库污染篡改演示沙盒**：在内存中对中段节点金额模拟恶意 DBA 暗改 `+¥500.00`，毫秒级揪出哈希失配节点及下游受牵连链段，随后开启独立 `START TRANSACTION ... SELECT ... ROLLBACK` 事务复核真实物理表 `100%` 零改动。

#### 4.1.3 数据来源与真实采集溯源说明

为在课程设计中兼顾“真实高校组织架构、权威空间校历锚点与个人学业/通讯隐私保护”，系统构建了完整的 **三层分级数据溯源体系**，详细字段级台账归档于 [DATA_SOURCES_AND_PROVENANCE.md](./DATA_SOURCES_AND_PROVENANCE.md)（`v11.0.0` 生产版本全库共计 **24 张物理表、23,049 行全非空记录**，较 v9 的 4,014 行增长 **`+474.2%` / `5.74×`**）：

1. **第一层级：一手真实三届学籍与师资名册（100% 真实对齐，零虚构人名）**
   - 依据学院教务与学生工作备案名册，完整录入 **2024 级（`IEEE202401`，60 人）+ 2025 级（`IEEE202501`，62 人）+ 2026 级（`IEEE202601`，49 人）= 171 名真实在籍本科生** 的 10 位真实学号与姓名，以及 **1 名专职辅导员 `陆承安`（`T2024001`）+ 4 名班主任（方致远、宋景明、韩修远、苏婉清）+ 53 名真实学业导师 = 58 名真实教职工** 的双向指导配对关系。
   - 忠实还原原始名册中的 **6 条导师异动边界状态**（`mentor_remark`）：4 条“已换导师”（如 `2024401014` 阮明恺 $\to$ 常明哲、`2025681088` 罗承林 $\to$ 曹慧敏、`2025681091` 蔡星瑶 $\to$ 程砚秋、`2025100034` 赖初柔 $\to$ 汪书瑶）、1 条“导师离职”（`2024401048` 赖柏航 $\to$ 白清晏）及 1 条“待分配导师”（`2025104058` 魏瑞松，`mentor_teacher_id IS NULL`）。
2. **第二层级：学院与实验室官方公开爬取场景锚点（去宣传化重构）**
   - 师资职称、研究中心/研究所归属、公开学术邮箱与办公楼宇均采集核验自 **大数据系统计算技术国家工程实验室官网（`https://bdsc.szu.edu.cn/index.htm`）** 与 **深圳大学人工智能学院官网（`https://ai.szu.edu.cn/`）**；
   - 时间轴严格锚定 **深圳大学 2026–2027 学年第一学期官方校历（`https://www.szu.edu.cn/xxgk/xl.htm`）**（第 1 教学周 `2026-08-31` 开课、第 15 周四六级、第 19–20 周 `2027-01-04` 至 `2027-01-15` 期末考试周、寒假 `2027-01-25`）；
   - 空间地理严格考据深圳大学三校区真实楼宇边界：**沧海校区**（致真楼 1002/1007/1008 智算中心/1015 导师论坛室、致腾楼 223、致理楼、沧海社区春笛/夏筝/秋瑟/冬筑宿舍）、**粤海校区**（汇星楼、汇研楼、汇智楼、元平体育馆、文山湖乔木阁/乔林阁）与 **丽湖校区**（仅用于跨校区科研联调公假及毗邻深圳大学总医院门诊病假），同时将官网新闻转化为班级内部工单（如《导师论坛》考勤、大巴协议发票报销、算力券申领通知）。
3. **第三层级：零敏感学业成绩隐私合规与多学期仿真运行数据（全库 23,049 行）**
   - 所有手机号（虚拟测试号段）、宿舍门牌（按性别与真实社区分配）、班费专户（三届精确守恒 **`7,800.00 / 4,590.00 / 1,760.00` 元**：2024 级 `24,500.00 − 16,700.00 = 7,800.00`、2025 级 `20,140.00 − 15,550.00 = 4,590.00`、2026 级 `13,330.00 − 11,570.00 = 1,760.00`，跨 **28 个自然月** `2024-09`–`2026-12` 共 **863 笔流水**）、20 位模拟全电发票号、18 名班委分工及跨多学期日常互动均由确定性种子构建脚本（`scripts/generate_v10_seed.py` 与 `scripts/seed_builder/`）生成，不收录任何个人敏感成绩数据。全库 24 张物理表精确行数分布如下表 4-24-S 所示：

| 模块分组 | 物理表名与 `v11.0.0` 基准行数（共计 **23,049 行**，全部非空） |
| :--- | :--- |
| **组织与师资域（250 行）** | `class_info` (**3**), `student` (**171**), `teacher` (**58**), `committee_member` (**18**) |
| **活动与考勤域（9,843 行）** | `activity_category` (**5**), `activity` (**135**), `activity_registration` (**5,349**), `checkin_session` (**96**), `checkin_record` (**4,168**), `activity_summary` (**90**) |
| **阳光班费财务域（1,837 行）** | `class_fund_account` (**3**), `fund_budget` (**45**), `fee_collection_batch` (**13**), `fee_payment` (**736**), `expense_claim` (**177**), `fund_transaction` (**863**) |
| **治理与民主评议域（10,590 行）** | `notice` (**123**), `notice_read` (**6,467**), `leave_request` (**186**), `award_poll` (**24**), `award_candidate` (**150**), `award_vote` (**3,550**), `class_announcement` (**90**) |
| **防篡改 CDC 审计域（529 行）** | `sys_audit_change_log` (**529**) —— 创世 `#1`（`7c9afb8bd1ac9939...`）至链尾 `#529`（`02c3fc8ecb0b8279...`）零断点闭合 |

---

### 4.2 12 个高频复合/覆盖索引设计与最左前缀 / 执行计划优化分析

在 MySQL InnoDB 中，主码自动构建聚簇索引（Clustered Index），外码与 `UNIQUE KEY` 自动生成辅助索引。针对前端高频多条件筛选、倒序分页、定时巡检过期活动、存储过程跨表连接热点、导师名下学生覆盖扫描及 CDC 审计链溯源查询，本项目深度结合 **B+Tree 最左前缀匹配原则（Leftmost Prefix Principle）** 与 **MySQL 8.0 原生降序索引（Descending Index，`DESC` 物理逆序叶节点组织）** 特性，在 v9.0.0 内核中共计设计落地了 **12 个高含金量复合/覆盖索引**（其中 **`idx_activity_status_endtime`** 与 **`idx_cdc_table_time`** 为**纯非主键、非外键列**组成的业务复合索引，索引 9–12 为 v9.0.0 依据 `EXPLAIN ANALYZE` 实测定向增补的高频覆盖索引）：

```sql
-- 1. 活动大厅列表高频过滤与时间倒序复合索引
CREATE INDEX idx_activity_class_status_time
    ON activity (class_id, activity_status, start_time DESC);

-- 2. （纯非主外键列复合索引）加速定时事件与路由巡检关闭已过期开放/满员活动
CREATE INDEX idx_activity_status_endtime
    ON activity (activity_status, end_time);

-- 3. 阳光账本流水按专户+记账时间倒序+收支方向检索对账复合索引
CREATE INDEX idx_fund_trans_acc_time_type
    ON fund_transaction (account_id, trans_time DESC, trans_type);

-- 4. 专项预算下待审/已批报销单过滤与提交时间倒序复合索引
CREATE INDEX idx_expense_claim_bgt_status
    ON expense_claim (budget_id, audit_status, created_at DESC);

-- 5. 通知中心“置顶优先 -> 紧急等级 -> 发布时间倒序”多维排序消除 Filesort 索引
CREATE INDEX idx_notice_class_pin_level_pub
    ON notice (class_id, is_pinned DESC, notice_level, published_at DESC);

-- 6. 考勤结算存储过程免签核验全覆盖索引 (Covering Index)
CREATE INDEX idx_leave_stu_status_act
    ON leave_request (student_id, approval_status, activity_id);

-- 7. 活跃学子第二课堂积分荣耀榜降序复合索引
CREATE INDEX idx_student_class_points_status
    ON student (class_id, account_status, activity_points DESC);

-- 8. （纯非主外键列复合索引）JSON CDC 审计哈希链按源业务表过滤与审计时间倒序回溯复合索引
CREATE INDEX idx_cdc_table_time
    ON sys_audit_change_log (table_name, created_at DESC);

-- 9. （v9 新增覆盖索引）加速“我的指导学生”与 v_mentor_mentee_overview 按导师+活跃态+积分倒序检索
CREATE INDEX idx_student_mentor_status_class_pts
    ON student (mentor_teacher_id, account_status, class_id, activity_points DESC);

-- 10. （v9 新增复合索引）加速收缴批次下未缴学生名单定向筛选（扫描行 -93.8%）
CREATE INDEX idx_fee_payment_batch_status
    ON fee_payment (batch_id, pay_status, student_id);

-- 11. （v9 新增降序复合索引）加速导师工作台“待审报销单按提交时间倒序”查询并消除 Filesort
CREATE INDEX idx_expense_claim_status_created
    ON expense_claim (audit_status, created_at DESC, budget_id);

-- 12. （v9 新增覆盖索引）加速个人已投票记录校验与选票流式分组聚合（消除临时表）
CREATE INDEX idx_award_vote_voter_cand
    ON award_vote (voter_student_id, candidate_id);
```

#### 索引设计机理与 `EXPLAIN` 执行计划优化效果深度剖析

表 4-25 对比了引入上述 12 个复合/覆盖索引前后，MySQL 8.0 查询优化器在典型高频 SQL 上的 `EXPLAIN` 执行计划跃迁：

| 复合索引名称 | 目标高频查询 / 存储过程热点 SQL 模式 | 未建复合索引时退化表现 (`type` / `Extra`) | 命中复合索引后优化表现 (`type` / `Extra`) | 最左前缀与 MySQL 8.0 特性深度解析 |
| :--- | :--- | :--- | :--- | :--- |
| `idx_activity_class_status_time` | `WHERE class_id=1 AND activity_status='OPEN' ORDER BY start_time DESC` | 仅命中外键单列索引 `fk_activity_class`，产生 `Using where; Using filesort` 内存/磁盘排序 | `type = ref`，`Extra = Backward index scan` 或直接按 `DESC` 索引叶节点顺序吐出，**彻底消除 `Using filesort`** | 前两列等值匹配精准定位 `(class_id, status)` 子树，第 3 列 `start_time DESC` 天然有序；若不传 `activity_status` 仅查 `WHERE class_id=1` 仍满足最左前缀复用 |
| **`idx_activity_status_endtime`** | `sp_auto_close_expired_activities` 巡检 `WHERE activity_status IN ('OPEN','FULL') AND end_time < v_now` | 没有任何外键或单列索引可用，被迫执行 **`type = ALL` 全表扫描** | **`type = range`，`Extra = Using index condition`**，仅扫描过期时间范围叶节点后直接回表置 `ENDED` | **纯非主外键列复合索引典范**：等值/IN 列 `activity_status` 在前、范围比较列 `end_time` 在后，精准支撑每 5 分钟运行的定时事件与接口懒加载巡检 |
| `idx_fund_trans_acc_time_type` | `WHERE account_id=1 ORDER BY trans_time DESC LIMIT 10` 及按类型聚合对账 | 外键仅过滤 `account_id`，历史流水增长后每次打开驾驶舱均触发全专户流水 `Using filesort` | `type = ref`，顺着 `trans_time DESC` 叶链表仅扫描前 10 条记录即刻短路返回（Early Termination） | 将高频时间排序列 `trans_time DESC` 置于等值列 `account_id` 之后、低基数枚举 `trans_type` 之前，兼顾 Top-N 流水分页与索引条件下推（`Using index condition`, ICP） |
| `idx_expense_claim_bgt_status` | `v_class_fund_transparency` 视图关联子查询 `WHERE budget_id=? AND audit_status='APPROVED'` | 每次渲染预算透视视图需对挂靠报销单做回表过滤 | `type = ref`，**`Extra = Using index`（纯覆盖索引扫描，零聚簇索引回表！）** | 统计某预算下已批/待审单数 `COUNT(*)` 时，二级索引叶节点已完整包含 `(budget_id, audit_status)`，无需回表读取 `TEXT` 大字段 `claim_reason` |
| `idx_notice_class_pin_level_pub` | `WHERE class_id=1 ORDER BY is_pinned DESC, published_at DESC` 或混合等级排序 | 在 MySQL 5.7 中混合升降序 `ORDER BY` 必然失效触发 `Using filesort` | 利用 **MySQL 8.0 原生混合方向索引**（`is_pinned DESC` + `published_at DESC`），消除多列异向排序开销 | 贴合高校通知栏“置顶公告永远居首、同级按最新发布倒序”的核心交互范式 |
| `idx_leave_stu_status_act` | `sp_settle_activity_attendance` 中连接 `leave_request` 查找获批关联活动请假单 | 对每名未签到报名学生扫描其名下全部历史请假单并回表比对状态与活动 ID | `type = ref`，三列全匹配 `(student_id, approval_status, activity_id)` 高速过滤免签资格 | 专为考勤一键结算事务存储过程定制，缩短排他锁持有窗口，提升并发响应速度 |
| `idx_student_class_points_status` | 驾驶舱与学情榜单 `WHERE class_id=1 AND account_status='ACTIVE' ORDER BY activity_points DESC` | 全班学籍扫描 + 排序 `Using filesort` | `type = ref`，按积分降序直接顺序读取活跃学生，零额外排序开销 | 等值列 `(class_id, account_status)` 在前，范围/排序列 `activity_points DESC` 在后，教科书级践行最左前缀黄金法则 |
| `idx_cdc_table_time` | `WHERE table_name='expense_claim' ORDER BY created_at DESC LIMIT 20` 审计链按源表回溯 | 缺乏二级索引时必须全表扫描大体积 `JSON` 镜像行并执行 `Using filesort` | `type = ref`，依托 `(table_name, created_at DESC)` 倒序叶链表直接定位目标表最新审计记录，**彻底消除 `Using filesort`** | 纯非主外键列复合索引：将等值过滤列 `table_name` 与 MySQL 8.0 降序时间列 `created_at DESC` 组合，确保审计链长期增长后仍保持毫秒级定向溯源 |
| **`idx_student_mentor_status_class_pts`** | 导师名下学子筛选（`Q09b`/`Q13`）`WHERE mentor_teacher_id=? AND account_status='ACTIVE' ORDER BY class_id, activity_points DESC` | 仅命中外键单列索引 `fk_student_mentor`，需回表过滤并触发 `Using filesort` | **`type = ref`，`Extra = Using index`（覆盖索引）**，**彻底消除 `Using filesort`（`YES → NO`）**，`Q09b` 耗时 `0.0228 ms` | 将导师外键、活跃态、班级与积分降序合成覆盖索引，同时加速 `LATERAL + NO_BNL` 版 `v_mentor_mentee_overview` 与导师督导工作台 |
| **`idx_fee_payment_batch_status`** | 班费未缴名单查询（`Q06`）`WHERE batch_id=1 AND pay_status='UNPAID'` | 仅按联合主键 `PRIMARY (batch_id, student_id)` 扫描整批次 `32` 行后再过滤状态 | `type = ref` + Index Condition Pushdown，23,049 行库下扫描行数仅 **`5` 行**，耗时 `0.0165 ms` | 针对缴费批次中未缴记录占少数的高选择度过滤场景，跳过全部已缴学生叶节点 |
| **`idx_expense_claim_status_created`** | 导师工作台待审报销队列（`Q07`）`WHERE audit_status='PENDING' ORDER BY created_at DESC` | 由 `fund_budget` 驱动连接并触发 `Using filesort` 与临时表 | 由 `expense_claim` 驱动顺序扫描 `PENDING` 分支，**彻底消除 `Using filesort`（`YES → NO`）**，耗时 `0.0884 ms` | 专为跨三届待审批财务队列打造的降序复合索引，避免高频审批刷新触发文件排序 |
| **`idx_award_vote_voter_cand`** | 个人已投票校验与按投票人维度分组聚合（`Q10`） | 受限于唯一键 `(candidate_id, voter_student_id)` 前导列为 `candidate_id`，按投票人聚合需建临时表 | 启用覆盖索引流式分组（`Group aggregate`），在 **`3,550` 张选票** 规模下免临时表；配合 `Q10 STRAIGHT_JOIN` 小表 `award_candidate` 驱动实测提速 **`35.0×`**（`2.8600 ms → 0.0816 ms`） | 与 `uk_cand_voter` 形成对称双向索引，加速单人限票风控触发器及选民回执校验 |

---
### 4.3 5 个显式列名业务视图（Views）的设计与安全性价值

遵循实验指导书规范，本项目创建的全部 **5 个视图（共 120 个显式输出列）** 均杜绝使用 `SELECT *`，一律采用 **`CREATE OR REPLACE VIEW view_name (col_1, col_2, ...) AS SELECT ...` 显式列名清单声明**。这一工程规范不仅确保在 PowerDesigner 16.7 PDM 模型的 `View Properties -> Columns` 选项卡中完整解析出全部 120 个输出列的元数据，而且提供了坚实的外模式逻辑数据独立性与敏感字段物理隔离能力：

| 视图名称 | 底层联接基表集合 | 核心派生计算逻辑与 MySQL 8.0 特性 | 逻辑解耦与数据安全性价值 |
| :--- | :--- | :--- | :--- |
| **`v_activity_overview`**（32 列） | `activity` $\bowtie$ `class_info` $\bowtie$ `activity_category` $\bowtie$ `committee_member` $\bowtie$ `student` $\mathbin{\text{⟕}}$ `fund_budget` $\mathbin{\text{⟕}}$ `activity_summary` | 实时计算剩余名额 `GREATEST(max_participants - current_participants, 0)`、满员率百分比 `ROUND(current * 100.0 / max, 2)` 及复盘归档标志 `has_summary` | 将原本跨越 **7 张基表**的复杂多表连接封装为单一只读宽视图，同时彻底屏蔽发布班委的 `password_hash`、手机号等隐私列 |
| **`v_class_fund_transparency`**（28 列） | `fund_budget` $\bowtie$ `class_fund_account` $\bowtie$ `committee_member` $\bowtie$ `student` $\mathbin{\text{⟕}}$ `teacher` + `LEFT JOIN LATERAL` 报销单聚合 | 在 `v11.0.0` 中改用 **`LEFT JOIN LATERAL`** 一次索引探测同步聚合各预算的已批/待审报销笔数，实时派生剩余可用额度 `(planned_amount - used_amount)` 与执行率 `execution_rate_pct`，并列展示总账余额与低水位预警阈值 | 向班委与教师透视全班预算执行进度；针对普通学生，后端 `FinanceView` 进一步在 SQL 层隔离他人报销与全班总额，严守三角色边界 |
| **`v_notice_unread_tracker`**（16 列） | `notice` $\bowtie$ `student` (`ACTIVE`) $\mathbin{\text{⟕}}$ `notice_read` $\mathbin{\text{⟕}}$ `teacher` $\mathbin{\text{⟕}}$ `committee_member` $\mathbin{\text{⟕}}$ `student` | 采用 **`LEFT JOIN notice_read ... WHERE n.require_confirm = 1 AND nr.student_id IS NULL` 反半连接（Anti-Join）** 与 `/*+ JOIN_ORDER(n, s, nr, t, cm, cstu) */` 提示精准筛出未读学生，动态计算逾期标志 `is_overdue` 并用 `COALESCE` 格式化双源发布人 | **细粒度访问控制典范**：该视图包含未读同学手机号与宿舍号以便点对点督办，故在 RBAC 层**仅向 `role_committee` 与 `role_teacher` 授权 `SELECT`**，对普通学生仅提供本人未读过滤接口 |
| **`v_award_poll_leaderboard`**（23 列） | `award_candidate` $\bowtie$ `award_poll` $\bowtie$ `student` | 引入 **MySQL 8.0 命名窗口 `WINDOW w_poll AS (PARTITION BY ac.poll_id ORDER BY ac.vote_count DESC, s.activity_points DESC, ac.milestone_count DESC)`** 供 `vote_rank` 与 `is_within_quota` 复用，消除双次窗口物化并保持 `ac.poll_id` 投影与分区一致以触发 **Derived Condition Pushdown**（23,049 行库同库 A/B 实测提速 **`24.4×`**，`1.4200 ms → 0.0582 ms`） | **零敏感成绩隐私防火墙与无记名投票隔离**：完全剔除任何学业成绩敏感字段，并隔离底层 `award_vote` 中的实名防刷字段 `voter_student_id`，实现“后台实名防刷、前台绝对匿名、成绩零暴露” |
| **`v_mentor_mentee_overview`**（21 列） | `student` $\bowtie$ `class_info` $\mathbin{\text{⟕}}$ `teacher` + 5 路 `LEFT JOIN LATERAL` 相关聚合派生表 | 在 `v11.0.0` 中采用 **MySQL 8.0 原生 `LEFT JOIN LATERAL (...) ON TRUE` + `/*+ JOIN_ORDER(s, ci) NO_BNL(ci) */`** 消除全表聚合派生表物化与小表 Hash Join，在 23,049 行库实现 **0 全表扫描**：同库 A/B 实测单导师（2 人）提速 **`36.1×`**（`17.6000 ms → 0.4880 ms`，Cost `72,371.4 → 187.93`）、7 人峰值导师提速 **`15.0×`**（`17.5000 ms → 1.1700 ms`，Cost `253,299.1 → 614.30`） | **导师精准督导与零敏感学业边界**：面向学业导师与专职辅导员提供跨三届学情跟进全景，RBAC 层**独占授权 `role_teacher`**，严禁向学生或普通班委暴露跨届导师台账 |

---

### 4.4 两大核心建模点与六组 15 个触发器内核实现详解

选题 07 明确指定了两大核心数据库建模考察点：**“报名上限控制”** 与 **“班费收支预算强约束”**。本系统不仅完整实现了这两大核心机制，还进一步扩展出**已结算活动归档防删保护**、评优限额防刷票、资金流水只追加审计保护以及 **JSON CDC 变更数据捕获与 SHA-256 哈希链防篡改审计**，共在内核层构建了 **6 组 15 个触发器（11 个核心业务风控与归档保护触发器 + 4 个 `AFTER UPDATE` JSON CDC 防篡改审计触发器）**。

#### 4.4.1 核心建模点一：活动报名上限防超卖机制与已结算归档保护

在多用户并发抢报稀缺活动名额（如仅剩最后 1 个名额的汇智楼研讨室图书角活动）时，若仅依赖应用层先执行普通快照读 `SELECT current_participants` 判断未满再执行 `INSERT`，在 MySQL 默认的 `REPEATABLE READ`（可重复读 MVCC）隔离级别下，两个并发事务会同时读到旧值 `7/8` 并双双写入成功，酿成 `9/8` 超卖事故！为此，本系统构建了 **“三层纵深防御架构”**：

```mermaid
sequenceDiagram
    autonumber
    participant S1 as "并发学生事务 T1 (抢最后1席)"
    participant S2 as "并发学生事务 T2 (晚0.5ms到达)"
    participant Proc as "存储过程 sp_register_activity_safe"
    participant Lock as "InnoDB 行锁管理器 (activity PK)"
    participant Trig as "触发器组 trg_before / after_activity_reg"

    S1->>Proc: CALL sp_register_activity_safe(act_id, stu_1)
    S2->>Proc: CALL sp_register_activity_safe(act_id, stu_2)
    Proc->>Lock: T1 执行 SELECT ... FROM activity WHERE id=act_id FOR UPDATE
    Lock-->>Proc: T1 获得主键单行排他锁 (X-Lock)
    Note over S2,Lock: T2 请求同一行 FOR UPDATE 被阻塞排队等待

    Proc->>Trig: T1 INSERT INTO activity_registration (7/8 < 8 校验通过)
    Trig->>Lock: T1 AFTER INSERT 更新 current_participants = 8, status = 'FULL'
    Proc->>Lock: T1 COMMIT 提交事务并释放 X-Lock
    Proc-->>S1: 返回 200 OK (成功抢占第8席，活动自动变更为 FULL)

    Lock-->>Proc: T2 唤醒获得 X-Lock (读取最新已提交状态 8/8 FULL)
    Proc->>Trig: T2 尝试 INSERT INTO activity_registration
    Trig-->>Proc: BEFORE INSERT 触发 SIGNAL SQLSTATE '45000' 名额已满拦截!
    Proc->>Lock: EXIT HANDLER 捕获异常执行 ROLLBACK / ROLLBACK TO SAVEPOINT
    Proc-->>S2: 抛出 Error 1644 (前端弹出触发器拦截警报横幅)
```

1. **第一道防线（存储过程悲观排他行锁串行化）**：`sp_register_activity_safe` 在事务入口立即执行 `SELECT COUNT(*) INTO v_act_exists FROM activity WHERE activity_id = p_activity_id FOR UPDATE;`，在目标活动主键记录上施加排他锁（X-Lock），强制将针对同一场活动的并发抢报请求在内核锁队列中串行化，同时通过检测 `@@autocommit` 自动切换 `START TRANSACTION` 或 `SAVEPOINT sp_reg_act_guard`，完美兼容外层嵌套事务调用。
2. **第二道防线（4 个 `BEFORE/AFTER` 触发器全生命周期状态机）**：即使绕过存储过程直接对 `activity_registration` 执行裸 `INSERT` 或 `UPDATE`，触发器组依然无死角驻守：

```mermaid
stateDiagram-v2
    [*] --> OPEN : "班委发布活动 (current = 0 < max)"
    OPEN --> OPEN : "学生报名成功 且 current + 1 < max"
    OPEN --> FULL : "trg_after_reg_insert/update 抢占最后一席 (current = max)"
    FULL --> FULL : "后续抢报触发 trg_before SIGNAL 45000 硬性阻断"
    FULL --> OPEN : "已报学生取消退报 trg_after_reg_update (current - 1 < max)"
    OPEN --> ENDED : "sp_settle_activity_attendance 考勤结算 或 sp_auto_close_expired_activities 自动归档"
    FULL --> ENDED : "sp_settle_activity_attendance 考勤结算 或 sp_auto_close_expired_activities 自动归档"
    OPEN --> CANCELLED : "活动因故取消"
    ENDED --> [*]
    CANCELLED --> [*]
```

同时，第 2 组触发器 **`trg_before_activity_delete`**（`BEFORE DELETE ON activity`）精准守护活动删除边界：当 `checkin_session` 中存在 `session_status = 'SETTLED'` 的关联记录时，触发 `SIGNAL SQLSTATE '45000'` 阻止误删已完成考勤与积分发放的历史活动档案；而对于尚未结算的新建/草稿活动则允许班委安全删除清理。
3. **第三道防线（表级物理 `CHECK` 兜底约束）**：`activity` 表定义 `CONSTRAINT chk_act_curr_participants CHECK (current_participants >= 0 AND current_participants <= max_participants)`，确保任何极端情况下数据库物理页绝不可能落盘超额数值。

#### 4.4.2 核心建模点二：阳光班费三重硬约束与不可篡改审计流水机制

围绕班级经费“一分一厘皆有预算出处、每笔核销皆留不可篡改铁证”的治理目标，系统设计了 `expense_claim` 审批核销触发器对（第 3 组）与 `fund_transaction` 审计保护触发器对（第 5 组）：

```mermaid
flowchart LR
    Approve["辅导员/班主任提交 UPDATE expense_claim SET audit_status = 'APPROVED'"]
    Before["trg_before_expense_claim_approve (BEFORE UPDATE + FOR UPDATE 锁预算与专户)"]
    Chk0{"原状态已为 APPROVED 企图回退?"}
    Chk1{"拦截1: 挂靠专项预算 approval_status = 'APPROVED'?"}
    Chk2{"拦截2: used_amount + claim_amount <= planned_amount?"}
    Chk3{"拦截3: 专户 current_balance >= claim_amount?"}
    Block["SIGNAL SQLSTATE '45000' 阻断并全事务回滚"]
    After["trg_after_expense_claim_approve (AFTER UPDATE 原子核销)"]
    Step1["1. UPDATE fund_budget: used_amount += claim_amount"]
    Step2["2. UPDATE class_fund_account: current_balance -= claim_amount, total_expense += claim_amount"]
    Step3["3. INSERT fund_transaction: 自动生成 TRX-EXP 不可篡改支出流水"]

    Approve --> Before --> Chk0
    Chk0 -->|"是 (非法篡改)"| Block
    Chk0 -->|"否 (PENDING -> APPROVED)"| Chk1
    Chk1 -->|"否 (预算未获批)"| Block
    Chk1 -->|"是"| Chk2
    Chk2 -->|"否 (超出专项剩余额度!)"| Block
    Chk2 -->|"是"| Chk3
    Chk3 -->|"否 (专户总余额不足!)"| Block
    Chk3 -->|"是 (三重风控全通过)"| After
    After --> Step1 & Step2 & Step3
```

1. **三重财务红线与并发防重审前置拦截（`trg_before_expense_claim_approve`）**：
   - **防回退篡改与并发防重审**：若 `OLD.audit_status = 'APPROVED' AND NEW.audit_status <> 'APPROVED'`，立即抛出 `45000` 严禁已入账单据回退；v9.0.0 进一步新增 `OLD.audit_status <> 'PENDING' AND NEW.audit_status IN ('APPROVED', 'REJECTED')` 终审防重入守卫，彻底阻断并发重复审批覆盖审定结果或二次扣款；
   - **加锁读取预算与总账**：当 `PENDING -> APPROVED` 时，通过 `SELECT ... FROM fund_budget fb JOIN class_fund_account cfa ... FOR UPDATE` 同时锁定所挂靠的专项预算行与班级阳光总账行；
   - **逐级精准报错**：依次核验 `v_bgt_status <> 'APPROVED'`（预算未批拦截）、`v_used + NEW.claim_amount > v_planned`（**预算超支拦截，如预置演示单 `claim_id=9`（`CLM2026120601`）所挂靠预算 `#2` 剩余 `120.00` 元而申请报销 `180.00` 元时，内核明确提示超出 `60.00` 元**）以及 `v_curr_balance < NEW.claim_amount`（总账可用余额不足拦截）。
2. **三表联动核销与自动生流水（`trg_after_expense_claim_approve`）**：
   审批一旦放行，`AFTER UPDATE` 触发器在同一原子事务中自动递增 `fund_budget.used_amount`、扣减 `class_fund_account.current_balance` 并累加 `total_expense`，同时向 `fund_transaction` 插入完整的 `EXPENSE` 审计流水。
3. **只追加（Append-Only）不可篡改流水账保护组（第 5 组触发器）**：
   通过 `trg_before_fund_trans_update` 与 `trg_before_fund_trans_delete` 无条件触发 `SIGNAL SQLSTATE '45000'`，锁定任何已落盘历史资金流水严禁篡改或物理删除。
4. **评优资格审查、候选人自投禁令与单人票数上限防刷票组（第 4 组触发器）**：
   `trg_before_award_vote_insert` 在 `uk_cand_voter` 基础上拦截非 `VOTING` 时间窗投票、拦截对非 `QUALIFIED` 候选人投票、**硬拦截候选人本人给自己投票（`v_cand_student_id = NEW.voter_student_id`，抛 `SQLSTATE '45000'`）**及拦截超出 `max_votes_per_student` 上限刷票；`trg_after_award_vote_insert` 原子递增 `award_candidate.vote_count`。

#### 4.4.3 第 6 组触发器：4 个 `AFTER UPDATE` JSON CDC 防篡改审计触发器与链尾行锁设计

为了对全班最敏感的四类审批状态机（专项预算审批、报销终审核销、请假审批与返校销假、评优候选人资格审定）实现数据库原生级变更留痕（Change Data Capture, CDC），系统在 `02_views_triggers_procs.sql` 中挂载了第 6 组共 **4 个轻量级 `AFTER UPDATE` JSON CDC 防篡改审计触发器**：

1. **精准字段差异门控（防日志噪声污染）**：每个 CDC 触发器均通过空安全比较运算符 `NOT (OLD.<status_col> <=> NEW.<status_col>)` 精确过滤业务状态跃迁——例如 `trg_cdc_after_budget_update` 仅在 `approval_status` 变更时捕获，`trg_cdc_after_candidate_update` 仅在 `qualify_status` 变更时捕获（记录 `milestone_count` 与 `qualify_status` 镜像，规避高频投票写放大）。
2. **显式触发顺序链（`FOLLOWS` 约束）**：`trg_cdc_after_claim_update` 显式声明 `AFTER UPDATE ON expense_claim FOR EACH ROW FOLLOWS trg_after_expense_claim_approve`，确保账务流水落库后再追加 CDC 哈希链节点。
3. **链尾行锁防并发分叉（`ORDER BY audit_id DESC LIMIT 1 FOR UPDATE`）**：读取前驱摘要 `v_prev_hash` 时对 `sys_audit_change_log` 当前链尾施加 InnoDB 排他行锁，防止并发审批分叉，随后调用 `SHA2(..., 256)` 写入链式存证。

表 4-26 汇总了全库 6 组共 15 个触发器的挂载点与内核职责清单：

| 组别 | 触发器名称 | 宿主表 | 触发时机与事件 | 核心风控拦截条件 / 派生同步动作 |
| :---: | :--- | :--- | :--- | :--- |
| 第1组 | `trg_before_activity_reg_insert` | `activity_registration` | `BEFORE INSERT` | `FOR UPDATE` 锁定活动行；校验学生账号为 `ACTIVE`（拦截停用账号 `SUSPENDED` 报 1644）、活动存在且非结束/取消、未超截止期、`current < max` 且非 `FULL` |
| 第1组 | `trg_after_activity_reg_insert` | `activity_registration` | `AFTER INSERT` | 原子执行 `current_participants + 1`，达上限自动将 `OPEN` 置为 `FULL` |
| 第1组 | `trg_before_activity_reg_update` | `activity_registration` | `BEFORE UPDATE` | 重报激活时校验学生账号为 `ACTIVE` 并重验名额与时效；退报时拦截已 `ENDED` 活动事后取消 |
| 第1组 | `trg_after_activity_reg_update` | `activity_registration` | `AFTER UPDATE` | 重报 `+1` 满额置 `FULL`；退报 `-1` 释放名额并将原 `FULL` 自动恢复为 `OPEN` |
| **第2组** | **`trg_before_activity_delete`** | **`activity`** | **`BEFORE DELETE`** | **保护已完成考勤结算（`SETTLED`）的历史活动禁止删除，允许安全删除未结算草稿** |
| 第3组 | `trg_before_expense_claim_approve` | `expense_claim` | `BEFORE UPDATE` | 禁已批单回退与终审并发重复审批（`45000`）；`FOR UPDATE` 锁校验预算已批、未超预算剩余额、未超专户总余额 |
| 第3组 | `trg_after_expense_claim_approve` | `expense_claim` | `AFTER UPDATE` | 原子核增 `used_amount`、核减 `current_balance`、核增 `total_expense`、生成 `EXPENSE` 流水 |
| 第4组 | `trg_before_award_vote_insert` | `award_vote` | `BEFORE INSERT` | 校验 `VOTING` 时间窗、候选人 `QUALIFIED`、**严禁候选人本人给自己投票（1644）**、投票人在该评选下已投票数 `< max_votes` |
| 第4组 | `trg_after_award_vote_insert` | `award_vote` | `AFTER INSERT` | 原子更新 `award_candidate.vote_count = vote_count + 1` |
| 第5组 | `trg_before_fund_trans_update` | `fund_transaction` | `BEFORE UPDATE` | 无条件抛出 `SQLSTATE '45000'`，锁定历史资金流水不可篡改 |
| 第5组 | `trg_before_fund_trans_delete` | `fund_transaction` | `BEFORE DELETE` | 无条件抛出 `SQLSTATE '45000'`，锁定历史资金流水不可物理删除 |
| 第6组 | `trg_cdc_after_budget_update` | `fund_budget` | `AFTER UPDATE` | 捕获专项预算 `approval_status` 审批跃迁，记录前后 JSON 镜像并追加 SHA-256 哈希链 |
| 第6组 | `trg_cdc_after_claim_update` | `expense_claim` | `AFTER UPDATE` (`FOLLOWS`) | 紧随核销触发器之后捕获 `audit_status` 变更，将报销金额与审批意见写入防篡改审计链 |
| 第6组 | `trg_cdc_after_leave_update` | `leave_request` | `AFTER UPDATE` | 捕获请假审批（`APPROVED`/`REJECTED`）及学生返校销假（`REPORTED_BACK`）全状态迁移 |
| 第6组 | `trg_cdc_after_candidate_update` | `award_candidate` | `AFTER UPDATE` | 捕获评优候选人 `qualify_status` 资格审定与 `milestone_count` 变更，追加审计链 |

---

### 4.5 5 个存储过程、3 个存储函数与 1 个定时调度事件实现

除防超卖存储过程 `sp_register_activity_safe` 外，系统在 MySQL 8.0 服务端共构建了 **5 个存储过程（Procedures）**、**3 个存储函数（Functions）** 与 **1 个自动巡检定时事件（Event）**：

#### 4.5.1 考勤请假联动与阶梯积分结算存储过程（`sp_settle_activity_attendance`）
- **签名**：`sp_settle_activity_attendance(IN p_session_id INT, OUT p_present_cnt INT, OUT p_leave_cnt INT, OUT p_absent_cnt INT)`
- **六步原子批处理流水线**：① 排他锁 `FOR UPDATE` 防 `SETTLED` 重入；② 扫描已报名但未打卡且持有本活动 `'APPROVED'` 或 `'REPORTED_BACK'` 请假单的学生，自动补录 `'LEAVE'` 免签记录并备注请假单号；③ 其余未签到者补录 `'ABSENT'`；④ 对 `PRESENT` 发放全额积分、`LATE` 发放半额积分并累加 `student.activity_points`；⑤ 场次置 `SETTLED`、活动置 `ENDED`；⑥ 通过 `OUT` 参数回传三类考勤统计。

#### 4.5.2 班费缴纳核验入账存储过程（`sp_confirm_fee_payment`）
- **签名**：`sp_confirm_fee_payment(IN p_batch_id INT, IN p_student_id INT, IN p_channel VARCHAR(30))`
- **职责**：对 `fee_payment`、`fee_collection_batch` 与 `class_fund_account` 依次加 `FOR UPDATE` 行锁，拦截重复入账（`PAID`）或已关闭批次（`CLOSED`）；原子完成个人缴费状态置 `'PAID'`、批次 `paid_count + 1`（满员自动置 `'CLOSED'`）、专户 `current_balance` 与 `total_income` 同步核增，并生成 `TRX-INC-...` 不可篡改收入流水。

#### 4.5.3 基于 CTE 与 `DENSE_RANK()` 窗口函数的综合学情活跃度评估存储过程（`sp_student_engagement_ranking`）
- **签名**：`sp_student_engagement_ranking(IN p_class_id INT)`
- **算法模型**：采用 MySQL 8.0 **5 段式公用表表达式（`WITH reg_stats, attend_stats, mandatory_notice_cnt, notice_read_stats, vote_stats`）** 预先按学生维度聚合避免多路一对多笛卡尔积膨胀，随后构建综合活跃度指数公式：
  $$\text{EngagementScore}_i = 5.0 \times P_i + 6.0 \times A_i + 0.25 \times R^{\text{notice}}_i + 3.0 \times V_i$$
  最终通过 **`DENSE_RANK() OVER (ORDER BY s.activity_points DESC, attended_session_count DESC, confirmed_mandatory_count DESC, poll_votes_cast DESC)`** 输出无断层并列排名榜，驱动三届班级驾驶舱展示。

#### 4.5.4 过期活动与评优通道自动关闭存储过程及定时调度事件（`sp_auto_close_expired_activities` & `evt_auto_close_expired_activities`）
- **存储过程签名**：`sp_auto_close_expired_activities(OUT p_closed_activities INT, OUT p_closed_polls INT)`
- **执行机理**：依托复合索引 `idx_activity_status_endtime` 批量扫描 `activity_status IN ('OPEN', 'FULL') AND end_time < v_now` 的已过期活动并原子置为 `'ENDED'`，同时将 `poll_status = 'VOTING' AND end_time < v_now` 的评优投票项目自动置为 `'ENDED'`，分别返回两类关闭数量。
- **定时调度事件 `evt_auto_close_expired_activities`**：声明 `ON SCHEDULE EVERY 5 MINUTE ON COMPLETION PRESERVE ENABLE`，每 5 分钟在数据库后台自动调用 `CALL sp_auto_close_expired_activities(@closed_act, @closed_poll)`。部署运维基线要求在 `my.ini` / `my.cnf` 持久化配置 `event_scheduler = ON`（并通过 `05_backup_recovery_and_rbac_demo.sql` 与 `scripts/backup_restore_verify.py` 实时探针核验 `@@event_scheduler = 'ON'` 及事件 `STATUS = 'ENABLED'`）；同时在后端 `GET /api/activities` 路由执行懒加载调用，构成“后台定时事件 + 请求懒巡检”双保险。

#### 4.5.5 3 个 MySQL 8.0 存储函数（Stored Functions）
1. **`fn_budget_remaining_quota(p_budget_id INT) RETURNS DECIMAL(12,2)`**：`READS SQL DATA` 存储函数，安全核算指定专项预算的当前剩余可用额度 `GREATEST(planned_amount - used_amount, 0.00)`，对不存在的预算 ID 安全返回 `0.00`（实测预算 `#1` 返回 `350.00` 元，预算 `#2` 返回 `120.00` 元，与全库 **45** 项预算逐行精确一致）。
2. **`fn_notice_confirm_rate(p_notice_id INT) RETURNS DECIMAL(5,2)`**：`READS SQL DATA` 存储函数，动态计算指定通知所属班级在籍活跃学生（`ACTIVE`）已在 `notice_read` 完成回执确认的百分比（`0.00`–`100.00`，实测通知 `#1` 返回 `93.33%`，与全库 **123** 条通知独立 SQL 重算 100% 精确相等）。
3. **`fn_student_attendance_rate(p_student_id INT) RETURNS DECIMAL(5,2)`**：`READS SQL DATA` 存储函数，精准计算指定学生在所有已报名（`REGISTERED`）且已完成考勤结算（`SETTLED`）场次中的有效出勤率百分比（含 `PRESENT` / `LATE` / 获批 `LEAVE`，取值 `0.00`–`100.00`；若暂无已结算场次默认返回 `100.00`）。23,049 行库实测 `EXPLAIN ANALYZE` 根算子耗时仅 `0.0002 ms`，可直接安全嵌套于学生档案与督导报表查询中（亦在 `04_advanced_queries_showcase.sql` `Q12` 与前两函数协同运行）。

---

### 4.6 数据库三类角色最小权限（RBAC `CREATE ROLE` & 列级 `GRANT`）安全设计

为彻底杜绝“仅靠前端隐藏按钮、数据库全员裸奔 `root` 权限”的教学项目通病，本系统在 `02_views_triggers_procs.sql` 第五节利用 MySQL 8.0 原生 RBAC 角色体系构建了 **`role_student`、`role_committee`、`role_teacher`** 三级最小权限与 **细粒度列级授权（Column-Level `GRANT`）** 矩阵：

```sql
CREATE ROLE 'role_student', 'role_committee', 'role_teacher';

-- 角色继承：班委天然具备本班在籍学生基础权限
GRANT 'role_student' TO 'role_committee';

-- 典型列级授权 1：对学生与教师均物理屏蔽 student.password_hash 敏感哈希列，含学业导师关联字段
GRANT SELECT (student_id, class_id, student_no, real_name, gender, phone, email,
              dorm_room, political_status, activity_points, account_status, avatar_color,
              mentor_teacher_id, mentor_remark, created_at),
      UPDATE (phone, email, avatar_color) ON class_affairs_db.student TO 'role_student';

-- 典型列级授权 2：学生可申报实绩参评，仅限写入 milestone_count / honor_tags / achievement_statement
GRANT INSERT (poll_id, student_id, milestone_count, honor_tags, achievement_statement)
      ON class_affairs_db.award_candidate TO 'role_student';

-- 典型列级授权 3：班委拥有活动 CRUD（含删除未结算草稿）与编预算权，但无审批状态列写权限
GRANT INSERT, UPDATE, DELETE ON class_affairs_db.activity TO 'role_committee';
GRANT INSERT (account_id, applicant_id, term_name, budget_title,
              budget_category, planned_amount, budget_desc)
      ON class_affairs_db.fund_budget TO 'role_committee';

-- 典型列级授权 4：唯独指导教师角色拥有预算、报销、请假与评优资格的审批状态列 UPDATE 权
GRANT UPDATE (approver_id, approval_status, approval_comment, approved_at)
      ON class_affairs_db.fund_budget TO 'role_teacher';
GRANT UPDATE (auditor_teacher_id, audit_status, audit_opinion, audited_at)
      ON class_affairs_db.expense_claim TO 'role_teacher';
GRANT UPDATE (reviewer_teacher_id, approval_status, review_comment, reviewed_at)
      ON class_affairs_db.leave_request TO 'role_teacher';
GRANT UPDATE (qualify_status, review_remark)
      ON class_affairs_db.award_candidate TO 'role_teacher';

-- 视图与存储函数/过程执行授权（v_mentor_mentee_overview 独占授予 role_teacher）
GRANT SELECT ON class_affairs_db.v_mentor_mentee_overview TO 'role_teacher';
GRANT EXECUTE ON FUNCTION class_affairs_db.fn_budget_remaining_quota TO 'role_student', 'role_committee', 'role_teacher';
GRANT EXECUTE ON FUNCTION class_affairs_db.fn_notice_confirm_rate TO 'role_student', 'role_committee', 'role_teacher';
GRANT EXECUTE ON FUNCTION class_affairs_db.fn_student_attendance_rate TO 'role_student', 'role_committee', 'role_teacher';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_auto_close_expired_activities TO 'role_committee', 'role_teacher';
```

> [!NOTE]
> **数据库列级授权 × 应用层行级隐私双层纵深隔离与独立账号实测**：数据库内核通过 `role_student`、`role_committee`、`role_teacher` 强制执行**表级、列级与例程级最小权限**——并已在 `database/05_backup_recovery_and_rbac_demo.sql` 与 `scripts/backup_restore_verify.py` 中通过 `CREATE USER 'demo_*_rbac'@'localhost' ... DEFAULT ROLE 'role_*'` 独立连库完成 **25/25 项正负向越权拦截实测**（例如 `demo_stu_rbac` 查 `password_hash` 触发 `ERROR 1143`、查 `award_vote` 触发 `ERROR 1142`、`demo_comm_rbac` 擅改 `fund_budget.approval_status` 触发 `ERROR 1142`、`demo_tea_rbac` 删 `fund_transaction` 触发 `ERROR 1142`，演练完即删零残留）；在此之上，应用层 FastAPI JWT 与参数化 SQL 进一步执行**行级本人隐私隔离**（普通学生仅可见本人 `fee_payment` 与 `expense_claim`，并可通过 `PUT /api/auth/profile` 闭环更新本人 `phone`、`email`、`avatar_color`，与列级 `UPDATE` 授权一一对应）。

表 4-27 总结了三类数据库内核角色的关键安全隔离防线：

| 安全控制维度 | `role_student` (普通学生) | `role_committee` (班委管理员) | `role_teacher` (指导教师/辅导员) | 防御的越权攻击风险 |
| :--- | :--- | :--- | :--- | :--- |
| **密码哈希保护** | 仅列级 `SELECT` 非敏感列，屏蔽 `password_hash` | 继承隔离策略，屏蔽 `password_hash` | 同样屏蔽学生与教师 `password_hash` 列 | 防止通过只读查询拖库窃取 PBKDF2-SHA256 / SHA-256 哈希 |
| **未读督办与导师导学视图** | **无权限**（拒绝访问 `v_notice_unread_tracker` 与 `v_mentor_mentee_overview`） | `SELECT` `v_notice_unread_tracker`（无跨届导师视图权限） | **同时拥有 `v_notice_unread_tracker` 与 `v_mentor_mentee_overview` 授权** | 防止普通学生或班委越权窥探未读同学隐私及跨三届导师台账 |
| **预算编制与审批分离** | 只读基础信息，界面隐藏全班预算汇总 | 仅限 `INSERT` 申报列，**无权写 `approval_status`** | **独占 `UPDATE` 审批列**，无权伪造申报单 | 严格实现财务内控“编审分离”，杜绝班委自编自批 |
| **报销经办与核销分离** | 仅限 `INSERT` 采购发票申请列 | 继承申请权，无终审核销权 | **独占 `UPDATE (audit_status, ...)` 终审权** | 杜绝经办学生或生活委员私自改库核销套取班费 |
| **存储过程与函数隔离** | 可 `EXECUTE` `sp_register_activity_safe` 及 3 个只读存储函数 | 额外拥有 `sp_settle_activity_attendance`、`sp_confirm_fee_payment`、`sp_student_engagement_ranking`、`sp_auto_close_expired_activities` | 拥有 `sp_student_engagement_ranking`、`sp_auto_close_expired_activities` 及 3 个存储函数执行权 | 防止普通学生私自调用考勤结算或班费入账存储过程 |
| **审计流水与删除控制** | 仅 `SELECT`，全局 **0 `DELETE`** 权 | 仅对草稿 `activity`/`notice`/`class_announcement` 具备受控删权（受 `trg_before_activity_delete` 保护），资金流水 0 删改权 | **除自主发布通知表 `notice` 外，对全部核心业务表、资金流水与审计表均 0 `DELETE` 权** | 结合第 2 组与第 5 组触发器锁死已结算活动与账史安全 |
| **CDC 哈希链审计隔离** | **无直接查询权限** | 仅 `SELECT` 只读查阅，无写入/删改权 | 仅 `SELECT` 只读查阅，无写入/删改权 | 写入完全收口至第 6 组 CDC 触发器，杜绝审计篡改 |

---

### 4.7 SAP PowerDesigner 16.7 三层模型跨层一致性与零重叠实测校验

为彻底杜绝课程设计中常见的“概念模型、逻辑模型、物理模型与实际 MySQL 建库脚本各说各话”以及模型画布节点重叠错乱问题，项目编写了严苛的自动化 XML 模型与 SQL 跨层校验器（`models/verify_pd_models.py`），对全部三层模型文件执行 XML 语法签名校验、全局 `Id` 与 `ObjectID` UUID 唯一性扫描、100% 引用标签类型匹配检验、零敏感学术词扫描、与 SQL 脚本（`01_schema_tables.sql` + `02_views_triggers_procs.sql`）逐表逐列逐索引对账，以及所有画布符号 `a:Rect` 矩形两两碰撞检测。实测 **100% 零错误通过**，核心实测指标汇总如表 4-28 所示：

| 模型层次与交付文件 | 核心结构对象规模实测 | XML 对象与引用完整性 | 画布节点数与零重叠几何校验 | 与 MySQL 实库跨层一致性对账 |
| :--- | :--- | :--- | :--- | :--- |
| **概念数据模型（CDM）**<br/>`IEEE_Class_Affairs_Platform.cdm` | **22 实体**（21 核心业务 + `sys_audit_change_log`）+ **2 带属性 Merise 关联**（`notice_read`, `fee_payment`）+ 3 条 1:1 DominantRole + **39 条 1:N**（含 `fk_student_mentor`）+ 4 条 AssociationLink | **587 个模型对象**，**510 处引用** 100% 类型匹配闭环（0 悬空引用） | **24 画布节点**，两两重叠数 **= 0**（最小净间距 `16,400` 单位） | 完整覆盖三届学籍导师制与零敏感学术数据建模规范，`Notation=2` (`E/R + Merise`) |
| **逻辑数据模型（LDM）**<br/>`IEEE_Class_Affairs_Platform.ldm` | **24 逻辑实体**（含 2 个复合主键关联实体）+ **46 条含 `RelationshipJoin` 逻辑联系** | **486 个模型对象**，**463 处引用** 100% 类型匹配闭环（0 悬空引用） | **24 画布节点**，两两重叠数 **= 0**（最小净间距 `16,400` 单位） | 与 24 个 BCNF 关系模式及 46 条外键关系 1:1 精确映射 |
| **物理数据模型（PDM）**<br/>`IEEE_Class_Affairs_Platform.pdm` | **24 张物理表（257 列）** + **46 条外键** + **12 个复合索引** + **5 个显式列视图（120 列）** | **665 个模型对象**，**534 处引用** 100% 类型匹配闭环（0 悬空引用） | **29 画布节点**（24 表 + 5 视图），两两重叠数 **= 0**（最小净间距 `11,000` 单位） | 与 `01_schema_tables.sql` + `02_views_triggers_procs.sql` **100% 逐项对齐** |
| **MySQL 8.0.40 物理实库**<br/>`class_affairs_db` | **24 表（257 列、总计 23,049 行全非空）** + **46 外键（0 孤儿记录）** + **41 CHECK** + **12 复合索引** + **5 视图（120 列）** + **15 触发器** + **5 存储过程** + **3 存储函数** + **1 定时事件** | 全部外键参照、三大专户班费黄金恒等式（`7,800.00 / 4,590.00 / 1,760.00` 元）与 **529 条 CDC SHA-256 哈希链**实时验真通过 | 同步通过 `GET /api/kernel/schema-topology` 输出 24 表 46 外键元数据，在 Swagger `/docs` 及自动化校验脚本中实时验真 | 与 PDM 物理模型及三角色 RBAC 授权脚本完全一致 |

> [!TIP]
> **PowerDesigner 物理模型矢量图插槽（图 4-1）**：提交 Word 终稿时，建议在此处插入由 `models/IEEE_Class_Affairs_Platform.pdm` 导出的 `.emf` 矢量图（29 个画布节点、0 重叠，含 24 张物理表与 5 个显式列视图），并可附 PowerDesigner `View Properties -> Columns` 与 `Ctrl+G` 生成 SQL 预览截图。

---

### 4.8 数据库备份、快照回滚与灾备恢复机制

为响应 Lab 04 对数据库可靠性（Durability）、灾难恢复（Disaster Recovery）与运维可回滚能力的完整工程要求，本项目围绕 `class_affairs_db` 构建了 **“引擎持久化基线 + 一致性热备与 Binlog PITR + 事务嵌套 `SAVEPOINT` 演练 + Git Tag 双向快照 + 自动化沙盒还原验证”** 五层灾备体系，核心脚本落盘于 `database/05_backup_recovery_and_rbac_demo.sql`、`scripts/snapshot_and_rollback.py` 与 `scripts/backup_restore_verify.py`。

#### 4.8.1 MySQL 8.0 双 1 持久化基线与 `event_scheduler = ON` 运维核验

在生产级 InnoDB 部署中，通过以下 `[mysqld]` 参数基线保障已提交事务零丢失、支持行级时间点恢复，并确保定时巡检事件持续生效：
- **`innodb_flush_log_at_trx_commit = 1`**：每次事务 `COMMIT` 强制将 Redo Log 刷入物理磁盘，彻底规避操作系统宕机导致的已提交财务流水与选票丢失；
- **`sync_binlog = 1` + `binlog_format = ROW`**：每次事务提交同步落盘二进制日志并记录行级前/后镜像，为精确到秒的 PITR 重放提供无歧义增量依据；
- **`transaction_isolation = REPEATABLE-READ`**：维持默认可重复读隔离级别，结合存储过程与触发器内的 `SELECT ... FOR UPDATE` 显式当前读行锁实现零幻读、零超卖；
- **`event_scheduler = ON`**：启动 MySQL 后台事件调度守护线程，保障 `evt_auto_close_expired_activities`（每 5 分钟自动关闭过期活动与评优通道）常态化运行。`database/05_backup_recovery_and_rbac_demo.sql` 第 1 部分内置了自动化参数合规判定查询，实时校验上述变量及 `information_schema.EVENTS` 元数据状态。

#### 4.8.2 `mysqldump` 一致性逻辑热备与基于 Binlog 的时间点恢复（PITR）

全库采用 InnoDB 引擎，因此备份方案选用 **`mysqldump --single-transaction --routines --triggers --events`** 逻辑热备策略：在备份开始瞬间自动开启 `REPEATABLE READ` 只读事务快照，利用 MVCC 多版本并发控制在不阻塞业务读写（零全局读锁 `FLUSH TABLES WITH READ LOCK`）的前提下导出包含全部 24 表结构与 23,049 行数据、5 个显式列视图、15 个触发器、5 个存储过程、3 个存储函数与 1 个定时事件的完整自洽 SQL 快照：

```bash
# 1. 全库一致性逻辑热备（InnoDB MVCC 零锁表快照 + 完整例程/触发器/事件）
mysqldump --host=127.0.0.1 --port=3306 --user=root \
  --default-character-set=utf8mb4 \
  --single-transaction --routines --triggers --events \
  --hex-blob --set-gtid-purged=OFF \
  --databases class_affairs_db > backup_class_affairs_full.sql

# 2. 核心账本与 CDC 审计链单表紧急热备
mysqldump --host=127.0.0.1 --port=3306 --user=root \
  --default-character-set=utf8mb4 \
  --single-transaction --hex-blob --set-gtid-purged=OFF --no-create-db \
  class_affairs_db class_fund_account fund_budget expense_claim \
  fund_transaction sys_audit_change_log > backup_finance_audit_urgent.sql

# 3. 全库逻辑还原与 Binlog 时间点恢复（PITR：全备还原 + 事故前增量重放）
mysql --host=127.0.0.1 --port=3306 --user=root --default-character-set=utf8mb4 < backup_class_affairs_full.sql
mysqlbinlog --no-defaults --database=class_affairs_db \
  --start-datetime="2026-12-20 00:00:00" --stop-datetime="2026-12-20 13:59:59" \
  binlog.000001 | mysql --host=127.0.0.1 --port=3306 --user=root --default-character-set=utf8mb4
```

#### 4.8.3 嵌套 `SAVEPOINT` 局部误操作灾难回滚演练

针对复杂维护事务中“局部语句误操作但需保留前序状态或安全全量撤回”的典型运维场景，`database/05_backup_recovery_and_rbac_demo.sql` 第 2 部分设计了可重复执行的嵌套保存点演练：
1. 开启显式事务 `START TRANSACTION;` 并设立外层保存点 `SAVEPOINT sp_before_disaster;`；
2. 模拟**事故 A**（误改首条 `notice.title`），随后设立内层保存点 `SAVEPOINT sp_before_accidental_delete;` 并模拟**事故 B**（误删最新一条 `class_announcement`）；
3. 执行 **`ROLLBACK TO SAVEPOINT sp_before_accidental_delete;`** 精准撤销事故 B，实时断言公告总数 100% 复原而事故 A 状态仍保留；
4. 执行 **`ROLLBACK TO SAVEPOINT sp_before_disaster; RELEASE SAVEPOINT sp_before_disaster; ROLLBACK;`** 彻底撤回全部演练变更，并在事务外验证原始通知标题与公告记录 100% 零污染复原（同时对 `fund_transaction` 的任何误删/误改由只追加触发器在执行前直接抛出 Error `1644` 硬拦截）。

#### 4.8.4 Git Tag × 逻辑快照双锚点回退与自动化还原验真闭环

1. **双向可回退基础设施（`scripts/snapshot_and_rollback.py`）**：将 `mysqldump` 生成的逻辑全库快照、SHA-256 校验和与元数据登记于 `database/snapshots/manifest.json`，并与 Git Commit / Git Tag 双向绑定。运维人员可通过 `snapshot`、`list`、`rollback --tag <tag>` 一键将代码仓库与 MySQL 实库原子回退至任意历史里程碑版本，并自动触发 `verify_db_integrity.py` 回归核验。
2. **全自动备份还原与原生 RBAC 门禁（`scripts/backup_restore_verify.py` · `3/3 PASS`）**：每次版本发布前，套件自动执行三项严苛验收并全部达成 **PASS**：
   - **`TEST 1`（真实全库热备 $\to$ 独立沙盒还原 $\to$ 100% 逐项对账）**：对实库 `class_affairs_db` 执行真实 `mysqldump --single-transaction --routines --triggers --events` 热备，导出 **`3,626 KB`** 完整 SQL 备份文件；自动创建临时沙盒库 `class_affairs_restore_verify_tmp` 并完整导入还原；逐项核对全部 **24 张基表 `23,049` 行记录**、三届专户精确结余（**`7,800.00 / 4,590.00 / 1,760.00` 元**）以及 **5 视图 / 15 触发器 / 5 存储过程 / 3 存储函数 / 1 定时事件** 100% 完全等价；最后自动 `DROP DATABASE` 并删除临时备份文件，断言零残留；
   - **`TEST 2`（嵌套 `SAVEPOINT` 灾难回滚与只追加防篡改验真）**：自动复现两级保存点精准回滚及 `fund_transaction` 1644 拦截，断言零数据污染；
   - **`TEST 3`（原生 RBAC 权限审计 + 独立账号负向越权实测 · `25/25 PASS`）**：解析三角色 `SHOW GRANTS` 并动态创建临时最小权限账号绑定 `DEFAULT ROLE`，独立建立 PyMySQL 连接实测 **25/25** 项敏感列屏蔽、票箱隔离、编审分离与账本禁删规则，验证完毕立即 `DROP USER` 清理零残留。

---

## 第 5 章 系统架构实现（SZU AI · IEEE Governance Nexus）与核心验证测试

### 5.1 全栈分层架构、四身份专属工作台与内核可观测性设计

为充分展现数据库课程设计的内核深度，本项目摒弃了掩盖底层 SQL 细节的重型黑盒 ORM 框架，采用 **Python FastAPI + 原生参数化 `PyMySQL` 连接池 + Vue 3 (Composition API) + Vite + ECharts 5** 构建了全栈系统。界面视觉严格遵循 **80% Mineral Paper (`#F6F7F8`) + 15% 低饱和度深大酒红（SZU Wine `#7A0C35`）与牛津青灰蓝（Oxford Slate Navy `#182F53`） + 5% 古铜金（`#8A6A2F`）/ 学术鼠尾草绿（`#1F6A58`）** 锐利直角（`0px` 圆角）编辑室美学，系统整体四层技术架构如图 5-1 所示：

```mermaid
flowchart TB
    subgraph Client["前端四身份专属工作台与原生可信验真层 (Vue 3 + Vite + ECharts 5 · SZU Wine #7A0C35 × Oxford Navy #182F53)"]
        TopBar["生产级统一身份认证门户 (PBKDF2-SHA256 JWT登录 / 新生自助注册 / PUT /api/auth/profile 自助资料更新) & 全局跨表检索 (CommandPalette.vue)"]
        Workspace["四身份专属工作台: 普通学生(StudentWorkbench+班费申请) / 班委管理员(CommitteeWorkbench+班费管理+活动CRUD) / 专职辅导员与班主任(TeacherWorkbench跨三届督导与四项审批) / 学业导师(TeacherWorkbench导学台账)"]
        VerifyUI["业务页原生可信验真弹窗 (TriggerInterceptModal / LedgerAuditVerifyModal / PollIntegrityVerifyPanel / TranscriptVerifyModal) & Swagger /docs 内核实证接口"]
    end

    subgraph Gateway["FastAPI 网关中间件与生产鉴权层 (backend/main.py & auth.py)"]
        AuthGuard["RBAC 权限守卫: Bearer JWT 实名鉴权 + 新生注册 POST /api/auth/register + PUT /api/auth/password & /profile"]
        TraceMW["HTTP SQL 追踪注入中间件: ContextVar 协程级隔离追踪栈 + X-DB-Trace 响应头与 JSON _db_trace"]
        TrigHandler["DatabaseTriggerError 全局异常捕获器: 拦截 MySQL Error 1644 转换为结构化 400 风控载荷"]
    end

    subgraph DAL["原生数据库访问与内核对象识别层 (backend/db.py)"]
        Pool["线程安全 PyMySQL 连接池 + transaction() 上下文管理器 + Decimal/Datetime 无损序列化"]
        Detector["正则内核对象嗅探器: 自动分类 VIEW (v_*) / PROCEDURE (sp_*) / TRIGGER (45000) / TABLE"]
    end

    subgraph Kernel["MySQL 8.0.40 InnoDB 关系数据库内核层 (class_affairs_db · v11.0.0)"]
        Tables["24 张 BCNF 物理表 (257 列 / 23,049 行全非空) + 46 外键 (0 孤儿) + 41 CHECK + 12 复合/覆盖索引"]
        ViewsProcs["5 视图 (120 列 · LATERAL+NO_BNL & WINDOW w_poll) + 5 存储过程 + 3 存储函数 + 1 定时事件 (event_scheduler=ON)"]
        TriggersRBAC["6 组 15 触发器 (11 业务风控与归档保护 + 4 JSON CDC 哈希链审计 · 529 条) + 3 类原生列级 RBAC"]
    end

    TopBar & Workspace <-->|"RESTful JSON + X-DB-Trace / _db_trace 追踪载荷"| TraceMW
    TraceMW --> AuthGuard --> Pool
    Pool --> Detector
    Detector <-->|"参数化 SQL / CALL sp_* / SELECT v_*"| Tables & ViewsProcs & TriggersRBAC
    TriggersRBAC -.->|"SIGNAL SQLSTATE '45000' (Error 1644)"| TrigHandler
    TrigHandler -.->|"HTTP 400 trigger_blocked: true"| VerifyUI
```

#### 系统四大核心工程与界面架构亮点

1. **严格的“四身份专属工作台”界面隔离、全局跨表检索与 Lab 04 全功能闭环**：
   - **普通学生（`STUDENT` · `StudentWorkbench.vue`）**：导航栏切换为 **`个人工作台` / `班级活动` / `班费申请` / `班级通知` / `请假申请` / `评优投票` / `公告与总结` / `个人档案`**。其中 `班费申请`（`StudentFeeApplyWorkspace.vue`）严格投影展示本人待缴批次与本人报销申请进度，隐藏全班总账总额、他人缴费名册与预算余额；支持通过 `POST /api/auth/register` 完成新生学号正则校验与建档注册（同步更新 `class_info.student_count`），并通过 `PUT /api/auth/profile` 闭环更新本人 `phone`、`email` 与 `avatar_color`。
   - **班委管理员（`COMMITTEE` · `CommitteeWorkbench.vue`）**：导航栏切换为 **`班委工作台` / `活动组织` / `班费管理` / `通知督办` / `请假申请` / `评优投票` / `公告与总结` / `班级年鉴`**。具备活动完整 CRUD（发布、编辑重算 `OPEN`/`FULL`、结束/取消、删除未结算草稿）、6 位口令签到与结算、收缴核验与预算编制、以及集成于 **`公告与总结`（`AnnouncementsView.vue`）** 中心的 1:1 活动复盘总结撰写能力。
   - **专职辅导员与班主任（`TEACHER` · `COUNSELOR` / `HEAD_TEACHER` · `TeacherWorkbench.vue`）**：导航栏切换为 **`督导总览` / `活动考勤` / `经费审批` / `通知督导` / `请假审批` / `评优审查` / `公告与总结` / `班级档案`**，支持 **2024 / 2025 / 2026 三届一键切换**，聚焦 **预算审批、报销终审、请假审批、评优资格审查** 四大独立把关流，对活动与公告总结坚持只读督导，绝不展示越权写按钮。
   - **学业导师（`TEACHER` · `ACADEMIC_ADVISOR` · `TeacherWorkbench.vue` 导学台账）**：依托 `v_mentor_mentee_overview`（`LATERAL + JOIN_ORDER(s, ci) + NO_BNL(ci)` 视图）提供“我的学业导师名下学子”跨三届精准跟进卡片与学情预警，严守零敏感成绩边界。同时全站内置 **`CommandPalette.vue`（`Ctrl+K`）全局跨表指令检索面板**，按角色权限安全聚合检索活动、通知、公告、请假与学生档案。
2. **基于 `contextvars.ContextVar` 的无侵入 SQL 追踪中间件与业务页原生可信验真**：
   在 `backend/db.py` 中利用协程安全的 `ContextVar("sql_trace_list")` 为每次 HTTP 请求独立采集底层参数化 SQL、微秒级精确耗时、影响行数与命中的内核对象类别（`VIEW`、`PROCEDURE`、`TABLE`、`TRIGGER`），经 `backend/main.py` 全局中间件注入响应头 `X-DB-Trace` 与 JSON `_db_trace` 载荷供开发联调与 Swagger `/docs` 内核实证查阅；前端业务页面则保持克制纯净，仅在关键治理节点原生嵌入 **`LedgerAuditVerifyModal.vue`**（三届班费守恒与 529 条 CDC 链验真）、**`PollIntegrityVerifyPanel.vue`**（匿名投票凭证与 66.7% 法定人数核验）及 **`TranscriptVerifyModal.vue`**（官方实践档案 SHA-256 防伪核验）。
3. **原生 `SIGNAL SQLSTATE '45000'` 触发器异常全链路结构化弹窗闭环**：
   当触发器或存储过程抛出 `pymysql.err.OperationalError(1644, ...)`（如满员超报、超预算核销、候选人自投、停用账号报名或尝试删除已结算活动）时，`DatabaseTriggerError` 全局处理器将其封装为携带 `sqlstate: "45000"`、`trigger_blocked: true` 与内核拦截消息的结构化 HTTP 400 载荷，直接驱动前端 **`TriggerInterceptModal.vue`** 弹出清晰的触发器风控拦截说明。
4. **生产级统一身份认证（PBKDF2-SHA256 + JWT）与全栈代码卫生闭环**：
   前端 `App.vue` 严格采用真实学号/教工号/教师姓名 + 密码登录机制，完整支持 `POST /api/auth/login`、`POST /api/auth/register`、`PUT /api/auth/password` 与 **`PUT /api/auth/profile`** 自助资料更新（`password_hash VARCHAR(255)` 采用 120,000 轮加盐 PBKDF2-SHA256 哈希并向后兼容 64 位 SHA-256 种子平滑升级；所有生产页面均不暴露免密角色切换入口，仅后端保留开发接口供自动化回归测试使用）。后端 6 大路由（`14,186` 行）保持零 `SELECT *`、单次聚合 CTE 与学生隐私条件 SQL 下推；前端公共样式收敛至 `design-system.css` 与 `workbench-shared.css`，`impeccable` 零警告、`vite build` 零错误零警告、6/6 处 `v-html` 全部经过 XSS 清洗。

---

### 5.2 核心业务与边界强约束拦截测试用例表（15 项自动化沙盒实测）

为严格检验数据库物理约束、15 个触发器风控（含 `v11.0.0` 新增的候选人自投拦截与停用账号全路径拦截）、5 个存储过程并发锁控与巡检归档、3 个存储函数、529 条 JSON CDC 防篡改审计链及三届财务账目自洽性，项目运行 `python database/verify_db_integrity.py` 在独立 `autocommit=False` 事务沙盒中执行了 **15 项全链路校验（`TEST 1` $\sim$ `TEST 15`）并回滚零污染复核**，测试结果 **15/15（100% PASS）**（见表 5-1）：

| 用例编号 | 测试场景与预置条件 | 执行角色与输入操作 | 命中的底层内核对象 | 实测数据库响应与状态变迁结果 | 结论 |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **`TC-01`** | **满员活动第 16 人超额抢报拦截**：《南山高新园校友工位小规模走访与后端工程日常答疑（限15人）》（`activity_id=5`）预置名额 `15 / 15`，状态 `FULL` | `普通学生·许明川` (`2024150065`) 发起抢报 | `sp_register_activity_safe` (`FOR UPDATE`) $\to$ `trg_before_activity_reg_insert` | 触发器捕获 `v_curr_part (15) >= v_max_part (15)`，抛出 **`SQLSTATE '45000'`（Error 1644）：报名名额已满（15/15），无法继续报名**；事务原子回滚，人数保持 `15/15` | **PASS** |
| **`TC-02`** | **最后 1 席抢占自动跃迁 `FULL` 与退报自动恢复 `OPEN`**：《粤海校区汇智楼研讨室专业书漂流角整理与错题本互校》（`activity_id=6`）预置 `7 / 8` (`OPEN`) | `许明川` 抢报第 8 席 $\to$ 随后取消退报 | `sp_register_activity_safe` + `trg_after_activity_reg_insert` + `trg_before/after_activity_reg_update` | ① 抢报后人数变为 `8/8`，状态自动由 `OPEN` 跃迁为 `FULL`；② 退报后人数减为 `7/8`，状态自动由 `FULL` 恢复为 `OPEN` | **PASS** |
| **`TC-03`** | **超专项剩余预算 `60.00` 元报销审批红线拦截**：待审单 `claim_id=9`（`CLM2026120601`）挂靠预算 `#2` 核定 `600.00` 元、已用 `480.00` 元、**剩余仅 `120.00` 元，申请报销 `180.00` 元，超支 `60.00` 元** | `专职辅导员·陆承安` (`T2024001`) 点击 `claim_id=9`「批准核销」 | `trg_before_expense_claim_approve` (`FOR UPDATE` 锁预算与专户) | 触发器判定 `480.00 + 180.00 > 600.00`，抛出 **`SQLSTATE '45000'`：剩余额度为 `120.00` 元，本次申请报销 `180.00` 元（超出 `60.00` 元），无法核销**；单据保持 `PENDING`，2024 级总账 **`7,800.00`** 元分文未动 | **PASS** |
| **`TC-04`** | **合规报销单核销与自动生流水联动**：待审单 `claim_id=8`（`CLM2026120501`）挂靠预算 `#1`（剩余 `350.00` 元），申请报销 `260.00` 元 | `陆承安` 点击 `claim_id=8`「批准核销」 | `trg_before_expense_claim_approve` + `trg_after_expense_claim_approve` | 单事务内：① 报销单置 `APPROVED`；② `fund_budget.used_amount` 增加 `260.00` 元；③ 2024 级专户 `current_balance` 由 **`7,800.00` 扣减为 `7,540.00` 元**、`total_expense` 由 **`16,700.00` 增至 `16,960.00` 元**；④ 自动追加 `TRX-EXP-...` 流水 | **PASS** |
| **`TC-05`** | **恶意篡改或删除历史资金流水审计拦截**：对 `fund_transaction` 历史流水执行 `DELETE` 或 `UPDATE` | 执行 `DELETE FROM fund_transaction WHERE trans_id = 1` | `trg_before_fund_trans_delete` / `trg_before_fund_trans_update` | 瞬间触发 **`SQLSTATE '45000'`：班费资金流水为只追加审计账目，不可删除历史流水**，历史流水 0 行受影响 | **PASS** |
| **`TC-06`** | **评优重复投票与超个人票数上限防刷票拦截**：《2024级IEEE荣誉班年度班务服务标兵与优秀学生骨干民主评议》（`poll_id=2`）限投 `3` 票，许明川已投 `2/3` 票 | `普通学生·许明川` 先投第 3 票支持 `生活委员·沈嘉言`，再试投第 4 票 | `uk_cand_voter` 唯一索引 + `trg_before_award_vote_insert` + `trg_after_award_vote_insert` | ① 投第 3 票支持沈嘉言成功，得票原子 `+1`；② 尝试投第 4 票触发 **`SQLSTATE '45000'`：已达个人选票上限（3/3 票），不可超额投票** | **PASS** |
| **`TC-07`** | **班费缴费入账原子闭环**：2024 级收缴批次 `#1` 中 `许明川` (`student_id=7`) 为 `UNPAID` 状态 | `生活委员·沈嘉言` 调用 `CALL sp_confirm_fee_payment(1, 7, '支付宝班级小荷包')` | `sp_confirm_fee_payment` (`FOR UPDATE` 三表行锁) | 个人置 `PAID`，批次 `paid_count` 由 `47` 升至 `48`，专户余额同步增加 `100.00` 元（由 **`7,540.00` 升至 `7,640.00` 元**）并生成 `TRX-INC-...` 流水 | **PASS** |
| **`TC-08`** | **请假联动自动免签结算与积分发放**：《周五晚本班元平体育馆羽毛球双打约球与师生友谊赛》（`activity_id=7`，场次 `#5`，口令 `882026`）中，`叶知微` (`student_id=8`) 持有 `APPROVED` 请假单 `LV2026120501` | `许明川` 口令签到后，`班长·顾景行` (`2024401016`) 执行一键考勤结算 | `sp_settle_activity_attendance` + 覆盖索引 `idx_leave_stu_status_act` | 结算自动为 **`叶知微` 补录 `LEAVE`（系统联动获批请假单自动免签，单号 `LV2026120501`）**，其余未打卡自动记 `ABSENT` 并发放阶梯积分，场次锁为 `SETTLED` | **PASS** |
| **`TC-09`** | **三届 CTE + `DENSE_RANK()` 活跃度排行与三存储函数精确核算**：遍历 2024/2025/2026 三届班级、**45** 预算、**123** 通知与学生出勤率 | 调用 `sp_student_engagement_ranking(1/2/3)`、`fn_budget_remaining_quota`、`fn_notice_confirm_rate`、`fn_student_attendance_rate` | 5 段式 CTE + `DENSE_RANK() OVER` + 3 个存储函数 | 2024 级返回 `60` 人、2025 级 `62` 人、2026 级 `49` 人；3 个存储函数与独立 SQL 重算 100% 精确相等（预算 `#1` 余 `350.00` 元、通知 `#1` 确认率 `93.33%`、学生出勤率精确一致） | **PASS** |
| **`TC-10`** | **三届阳光班费恒等式 & 529 条 JSON CDC SHA-256 哈希链双引擎验真**：全库 3 专户 **863** 笔流水 + 4 大 CDC 触发器实时追加（沙盒增至 **533** 条） | 财务页 `LedgerAuditVerifyModal` 及 Swagger `/docs` 调用 `GET /api/kernel/cdc-audit` 与 `POST /api/kernel/cdc-tamper-demo` + 沙盒触发更新 | `sys_audit_change_log`, `trg_cdc_after_*_update`, `GET /api/kernel/cdc-audit`, `POST /api/kernel/cdc-tamper-demo` | ① 三届专户结余 **`7,800.00 / 4,590.00 / 1,760.00` 元** 与 **863** 笔流水逐行递推差额为 `0.00`；② MySQL `SHA2(256)` 与 Python `hashlib.sha256` 交叉验真 **529/529 节点**（沙盒 533/533）`100%` 链式闭合；内存篡改演练毫秒揪出破损链段且 `ROLLBACK` 零污染 | **PASS** |
| **`TC-11`** | **已结算活动防删保护 & 草稿活动安全删除**：分别对已结算活动 `#1` 和新建未结算草稿活动执行 `DELETE` | 尝试删除 `activity_id=1`（已结算），随后创建草稿活动并删除 | `trg_before_activity_delete` (`BEFORE DELETE ON activity`) | ① 删除已结算活动 `#1` 触发 **`SQLSTATE '45000'`：【考勤归档保护】该活动已完成考勤与素拓积分结算，不可直接删除历史活动**；② 新建未结算草稿活动成功删除放行 | **PASS** |
| **`TC-12`** | **过期开放活动自动巡检关闭**：插入 `end_time < NOW()` 且状态为 `OPEN` 的沙盒活动并执行巡检 | 执行 `CALL sp_auto_close_expired_activities(@ca, @cp)` | `sp_auto_close_expired_activities` + `idx_activity_status_endtime` + `evt_auto_close_expired_activities` | 返回 `@ca >= 1`，目标过期活动状态自动原子更新为 `ENDED`，定时事件 `evt_auto_close_expired_activities` 处于 `ENABLED` 运行态 | **PASS** |
| **`TC-13`** | **报销终审并发重复审批拦截（`TEST 13`）**：对已处于 `APPROVED` 终审状态的报销单 `claim_id=1` 再次发起核销更新 | 尝试执行 `UPDATE expense_claim SET audit_status = 'APPROVED' WHERE claim_id = 1` | `trg_before_expense_claim_approve` (`OLD.audit_status <> 'PENDING'` 守卫) | 瞬间抛出 **`SQLSTATE '45000'`（Error 1644）：该报销申请已完成终审，不可重复审批或覆盖审定结果**；杜绝并发竞态下的二次扣款与重复记账，事务完整回滚零污染 | **PASS** |
| **`TC-14`** | **评优候选人本人自投硬拦截（`TEST 14`）**：在 `VOTING` 评优项目中尝试以候选人本人 `student_id` 为自己投票 | 执行 `INSERT INTO award_vote (candidate_id, voter_student_id, ...) VALUES (cand_id, cand_stu_id, ...)` | `trg_before_award_vote_insert`（候选人本人自投禁令） | 瞬间抛出 **`SQLSTATE '45000'`（Error 1644）：民主评议严禁候选人本人给自己投票，请选择其他合规候选人**；候选人 `vote_count` 零变动、`award_vote` 零写入 | **PASS** |
| **`TC-15`** | **停用账号（`SUSPENDED`）全路径报名硬拦截（`TEST 15`）**：沙盒内将学生 `#7` 置为 `SUSPENDED`，依次测试直插报名、存储过程抢报与取消单重报三条路径 | 依次执行 ① 裸 `INSERT INTO activity_registration`；② `CALL sp_register_activity_safe(...)`；③ `UPDATE activity_registration SET reg_status='REGISTERED'` | `trg_before_activity_reg_insert` + `sp_register_activity_safe` + `trg_before_activity_reg_update` | 三条路径均精准抛出 **`SQLSTATE '45000'`（Error 1644）：当前学生账号已停用，无法报名/重新报名班级活动**；活动 `current_participants` 与报名表均零残留，回滚后学生 `#7` 恢复 `ACTIVE` | **PASS** |

---

### 5.3 系统高光内核实证与可信治理验证（五大专项实测）

为在课程设计答辩中把抽象的数据库内核理论转化为**现场可调用、数据可复现、零污染可回滚**的硬核实证，平台在「数据库内核实证接口集（`backend/routers/kernel_lab.py`，通过 Swagger `/docs` 及 `scripts/` 自动化套件直接验真）」、「阳光班费可信验真弹窗（`LedgerAuditVerifyModal.vue`）」、「班级数字年鉴（`ClassChronicleView.vue` / `TranscriptVerifyModal.vue` / `backend/routers/chronicle_dossier.py`）」与「民主评优中心（`PollIntegrityVerifyPanel.vue` / `backend/routers/affairs_governance.py`）」中构建了五大高光验证模块：

#### （1）多线程真实 PyMySQL 并发抢座「红蓝对抗」实证接口
- **实测机理（`POST /api/kernel/concurrency-arena`）**：在独立 InnoDB 沙盒表 `_tmp_arena_slot` 与 `_tmp_arena_slot_log` 上真实并发建立 $N$ 条独立 PyMySQL 服务端连接（默认 `threads = 16`、名额 `quota = 3`），通过 `threading.Barrier(N)` 同步发令起跑；请求结束前在 `finally` 块中彻底 `DROP TABLE` 并验证 `cleanup_verified = true`（零库表残留）。
- **红蓝对照实测结论**：红方（无锁 Read-Then-Write 对照组）稳定复现高并发 **TOCTOU 竞态超卖事故**；蓝方（`START TRANSACTION + SELECT ... FOR UPDATE` 实验组）在同等 16 线程冲击下严格放行 `quota = 3` 人、精准阻断其余 `13` 人，**实测 `oversell_count = 0`、`final_remaining = 0`**。

#### （2）MySQL 8.0 `EXPLAIN ANALYZE` + `IGNORE INDEX` 复合索引加速 A/B 实测
- **实测机理（`POST /api/kernel/explain-ab`）**：围绕核心复合索引实施严格白名单只读基准评测，先预热 InnoDB Buffer Pool，再对同一 SQL 依次执行 **A 组基线态（强制附加 `IGNORE INDEX (target_idx)`）** 与 **B 组优化态（正常命中复合/覆盖索引）** 的 `EXPLAIN ANALYZE` 真实执行树解析，量化输出加速比 `speedup_ratio`、扫描行缩减百分比 `rows_reduction_pct` 及 `eliminated_table_scan` / `eliminated_filesort` / `enabled_covering_index` 三项判定标志。

#### （3）实时 `SHOW GRANTS` 三角色最小权限（RBAC）矩阵核验
- **实测机理（`GET /api/kernel/rbac-grants`）**：后端直接向 MySQL 8.0 实时执行 `SHOW GRANTS FOR 'role_student'`、`SHOW GRANTS FOR 'role_committee'` 与 `SHOW GRANTS FOR 'role_teacher'`，通过词法解析器提取表级与列级权限并合并角色继承关系（`role_committee` $\supseteq$ `role_student`），动态验证 **列级屏蔽 `password_hash`、账本流水只读、终审权独占归属教师、学生全局零物理 `DELETE` 权限，以及教师除自主发布通知表 `notice` 外对其余全部核心业务表与审计流水均零 `DELETE` 权限**。

#### （4）官方第二课堂实践档案 SHA-256 防伪核验闭环
- **签发与公开验真（`GET /api/chronicle/students/{student_id}/transcript-cert` & `GET /api/chronicle/verify/{code}`）**：系统通过单次聚合 CTE 实时从 MySQL 聚合三届 171 名在籍学子真实活动出勤次数、班费缴清状态、评优荣誉数、民主投票参与数及五维成长雷达综合评分（**零敏感学业成绩与分数排名**），采用确定性加盐 SHA-256 摘要签发官方防伪核验码 **`IEEE-CCT-2026-XXXXXXXX`**，并在 `TranscriptVerifyModal.vue` 中支持任意核验方无需特权实时重算比对且严格脱敏。

#### （5）民主评优匿名投票凭证与 66.7% 法定人数进度仪
- **可核验无记名投票凭证（`POST /api/governance/candidates/{candidate_id}/vote` & `GET /api/governance/polls/{poll_id}/verify-receipt`）**：学生投票后系统基于 `(poll_id, vote_id, voted_at)` 与服务端盐值签发确定性匿名选票凭证 **`IEEE-VOTE-XXXXXXXX`**；验真 SQL 与返回值**物理隔离 `candidate_id` 与 `voter_student_id`**，实现“后台实名防刷、前台绝对匿名、选票可证计入而不可追溯投票对象”。
- **跨三届 24 场评优法定人数（Quorum）实测**：针对 2024 级（60 人）、2025 级（62 人）、2026 级（49 人）共 **24 场民主评优项目（150 名候选人、3,550 张选票）**，通过 `PollIntegrityVerifyPanel.vue` 实时核算去重参与率 `quorum_pct` 并对照 **66.7%（三分之二法定门槛 `_QUORUM_THRESHOLD_PCT = 66.7`）**。实测 24 场参与率稳定分布在 **`81.7%–98.0%`**，全部远超法定有效门槛。

表 5-2 汇总了五大高光内核实证与可信治理验证模块的核心技术指标：

| 专项编号 | 高光验证模块名称 | 后端 API 实证入口 | 核心数据库机理与实测关键指标 | 验证结论 |
| :---: | :--- | :--- | :--- | :---: |
| **`HL-01`** | **多线程真实 PyMySQL 并发抢座红蓝对抗** | `POST /api/kernel/concurrency-arena` | 16 条真实 PyMySQL 连接 + `threading.Barrier` 并发抢 3 席：红方无锁复现 TOCTOU 超卖，蓝方 `FOR UPDATE` 严格 **0 超卖**，独立沙盒表 `finally` 清理 0 残留 | **PASS** |
| **`HL-02`** | **`EXPLAIN ANALYZE + IGNORE INDEX` A/B 实测** | `POST /api/kernel/explain-ab` | Buffer Pool 预热 + 复合索引白名单对照，真实解析 `actual time`、`rows_scanned`、`speedup_ratio`，实证消除全表扫描/Filesort 并命中覆盖索引 | **PASS** |
| **`HL-03`** | **`SHOW GRANTS` 三角色权限最小化矩阵** | `GET /api/kernel/rbac-grants` | 实时解析 `role_student` / `role_committee` / `role_teacher` 原生授权：列级屏蔽 `password_hash`、账本流水只读、终审权独占归属教师、核心表删除权最小化 | **PASS** |
| **`HL-04`** | **官方实践档案 SHA-256 防伪核验** | `GET /api/chronicle/students/{id}/transcript-cert`<br/>`GET /api/chronicle/verify/{code}` | 聚合 CTE 实时聚合五维档案指标（零敏感成绩），确定性 SHA-256 签发 `IEEE-CCT-2026-XXXXXXXX` 防伪码；公开只读验真、零隐私泄露 | **PASS** |
| **`HL-05`** | **匿名投票凭证与 66.7% 法定人数进度仪** | `POST /api/governance/candidates/{candidate_id}/vote`<br/>`GET /api/governance/polls/{id}/verify-receipt` | 签发 `IEEE-VOTE-XXXXXXXX` 匿名凭证，验真 SQL 物理隔离投票对象；**24 场评优（150 候选人、3,550 票）** 参与率 `81.7%–98.0%` 全部超过 **66.7%** 法定门槛 | **PASS** |

---

### 5.4 `v11.0.0` 2.3 万行库 `EXPLAIN ANALYZE` 性能基准、高阶 SQL 实证、16 线程 ACID 压测与全栈自动化门禁

为将数据库调优、高阶查询表达力、并发控制、灾备恢复与安全边界从定性说明推进至可复现的定量工程证据，`v11.0.0` 在 **24 张基表、`23,049` 行跨 28 自然月多学期全量库（较 `v9.0` `4,014` 行增长 `+474.2%` / `5.74×`）** 上完成了全部 **6 套自动化验收门禁与高阶 SQL 验收套件（100% PASS）**：

#### （1）`EXPLAIN ANALYZE` 21 条核心查询基准与同库 4 组 A/B 结构性优化实测（[DB_QUERY_PERFORMANCE_REPORT.md](./DB_QUERY_PERFORMANCE_REPORT.md)）
在 `23,049` 行扩容库上，全部 **21/21** 条核心业务查询 0 报错通过，实测延迟全部 **`< 3.16 ms`**（区间 `0.0002 ms ~ 3.1600 ms`，中位耗时仅 **`0.113 ms`**）。进一步在**同一套 `23,049` 行库**上排除数据量干扰开展 4 组 A/B 结构性对照实测（每组 1 次预热 + 3 次 `EXPLAIN ANALYZE` 取中位数且校验结果集 100% 等价），核心提速汇总如表 5-3 所示：

| A/B 编号 | 业务场景与查询对象 | 优化手段（优化组 vs 对照组） | 结果等价 | Optimizer Cost (B → A) | 实测耗时 ms (B → A) | 实测提速 |
| :---: | :--- | :--- | :---: | ---: | ---: | ---: |
| **AB-1** | `v_mentor_mentee_overview`（`mentor_teacher_id=7`，2 人） | `LEFT JOIN LATERAL + JOIN_ORDER(s, ci) + NO_BNL(ci)` vs 传统 5 路全表 `GROUP BY` 派生表 | **PASS** (2 rows) | `72,371.4 → 187.93` | `17.6000 → 0.4880` | **`36.1×`** (`-97.2%`) |
| **AB-2** | `v_mentor_mentee_overview`（`mentor_teacher_id=3`，7 人峰值） | `LEFT JOIN LATERAL + JOIN_ORDER(s, ci) + NO_BNL(ci)` vs 传统 5 路全表 `GROUP BY` 派生表 | **PASS** (7 rows) | `253,299.1 → 614.30` | `17.5000 → 1.1700` | **`15.0×`** (`-93.3%`) |
| **AB-3** | `Q10` 评优选票统计（`poll_id=2`） | `STRAIGHT_JOIN` 小表 `award_candidate` 驱动 vs `JOIN_ORDER(av, ac)` 全扫 `award_vote` 索引 | **PASS** (49 rows) | `1,625.8 → 17.38` | `2.8600 → 0.0816` | **`35.0×`** (`-97.1%`) |
| **AB-4** | `v_award_poll_leaderboard`（`poll_id=2`） | Derived Condition Pushdown + `uk_poll_stu` + 命名窗口 `WINDOW w_poll` vs 禁用条件下推 | **PASS** (6 rows) | `3.51 → 3.17` | `1.4200 → 0.0582` | **`24.4×`** (`-95.9%`) |

#### （2）Lab 04 高阶 SQL 验收脚本实证（`database/04_advanced_queries_showcase.sql` · 15 题 / 23 条只读查询）
为完整覆盖 Lab 04 对复杂 SQL 查询与分析能力的考察，项目单独交付了零写库、幂等可重复执行的高阶 SQL 展示脚本 `database/04_advanced_queries_showcase.sql`（**15 个专题、共 23 条只读查询语句**），核心覆盖：
- **关系连接、嵌套子查询与关系除法（`Q01`–`Q03`）**：多域 `INNER/LEFT JOIN` 预聚合全景、相关标量与 `IN` 集合子查询、双层 `NOT EXISTS` 关系除法（精准检索本班全部已结算必修活动全勤且全库零缺勤的模范学生）；
- **OLAP 多维汇总与递归 CTE（`Q04`–`Q05`）**：`GROUP BY ... WITH ROLLUP + GROUPING()` 三届班级 × 活动分类 × 预算执行多维报表，以及 **`WITH RECURSIVE`** 递归生成连续自然月历并与资金流水左连接输出零断点现金流；
- **多级 CTE、现代窗口函数与 `LATERAL` 分组 Top-N（`Q06`–`Q09`）**：`DENSE_RANK` / `PERCENT_RANK` / `NTILE(4)` 四分位活跃分层、`LAG()` + `SUM() OVER (ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)` 逐笔余额递推审计、`LEFT JOIN LATERAL ... LIMIT 2` 导师名下 Top-2 指导学生画像及 `UNION ALL` 多轨班级大事记脉冲统计；
- **原生 `JSON_TABLE`、单语句 529/529 CDC 防篡改自检与 3 组 `EXPLAIN ANALYZE` 实战（`Q10`–`Q15`）**：利用 `JSON_EXTRACT` + **`JSON_TABLE`** 解析 `sys_audit_change_log` 提取报销与预算审定差额；在 `Q11` 中以单条纯 SQL 结合 **`LAG(entry_hash) OVER (ORDER BY audit_id) + SHA2(..., 256)`** 完成全库 **529/529** 条 CDC 哈希链零断点自检；在 `Q12` 中协同调用 3 大自定义存储函数；并在 `Q13`–`Q15` 中内置 3 组 `EXPLAIN ANALYZE` A/B 现场对比查询。

#### （3）16 线程 ACID 并发锁控与零死锁压测（`scripts/verify_concurrency_acid.py` · `5/5 PASS`, `522.4 ms`）
使用 `threading.Barrier` 在多条独立 InnoDB 连接与真实 HTTP 并发会话下构造四大高危竞态与死锁场景，总耗时仅 **`522.4 ms`**，达成 **0 死锁（MySQL Error 1213 = 0）、0 超卖、0 幻读超投、0 重复扣款与压测后 0 数据污染**：

| 压测项 | 并发拓扑与目标内核对象 | 实测并发断言结果 | 死锁数 (1213) | 结论 |
| :---: | :--- | :--- | :---: | :---: |
| **Test A** | **16 线程最后 1 席并发抢座**（`Barrier(16)` $\to$ `sp_register_activity_safe` 争抢 `max_participants=1`） | 精准成功 **`1`** 线程、MySQL `1644` 拦截 **`15`** 线程；`current_participants == 1` 且 `COUNT(REGISTERED) == 1` | **`0`** | **PASS** |
| **Test B** | **6 线程同人跨候选人并发超额投票锁**（`Barrier(6)` $\to$ `trg_before_award_vote_insert`，`max_votes=2`） | 精准落票 **`2`** 张、MySQL `1644` 拦截 **`4`** 次；消除 InnoDB `REPEATABLE READ` 幻读超投缺陷 | **`0`** | **PASS** |
| **Test C** | **8 线程并发重复审批报销单**（`Barrier(8)` $\to$ `POST /api/finance/claims/1/audit`，辅导员 `T2024001`） | **`8/8`** 被 HTTP `409/400` 拦截、`0` 次 `200`/`500`；`sys_audit_change_log` 维持 **`529`** 条无污染 | **`0`** | **PASS** |
| **Test D** | **12 线程报名/退报混合死锁折磨测试**（6 路 `sp_register_activity_safe` + 6 路按 `activity FOR UPDATE → activity_registration` 统一锁序退报） | 混合并发全程无循环等锁、`current_participants === COUNT(REGISTERED)` 强一致 | **`0`** | **PASS** |
| **Gate E** | **压测后零污染门禁复核** | 全库 24 表恢复 **`23,049`** 行、CDC **`529`** 条、三专户余额 **`7,800.00 / 4,590.00 / 1,760.00`** 元分文不差 | **`0`** | **PASS** |

#### （4）全栈 6 大自动化验收门禁总览
表 5-4 汇总了 `v11.0.0` 全链路 6 大自动化门禁套件的实测结果（全部 100% PASS，0 残留）：

| 门禁编号 | 自动化校验脚本 | 覆盖范围与核心校验要点 | 实测结果 |
| :---: | :--- | :--- | :---: |
| **Gate 1** | `database/verify_db_integrity.py` | 24 表 23,049 行、46 外键 0 孤儿、3 专户守恒、529 CDC 链、**15 项沙盒回滚测试（含 TC-14 自投拦截与 TC-15 停用账号全路径拦截）** | **15/15 PASS** |
| **Gate 2** | `models/verify_pd_models.py` | PowerDesigner CDM（24 节点）/ LDM（24 节点）/ PDM（29 节点）XML 完整性、零重叠几何校验与 SQL 跨层 100% 对账 | **PASS（0 重叠）** |
| **Gate 3** | `scripts/verify_concurrency_acid.py` | 16 线程抢座、6 线程跨候选投票、8 线程重复审批、12 线程混合锁序死锁测试与零污染复核 | **5/5 PASS（522.4 ms / 0 死锁）** |
| **Gate 4** | `scripts/verify_rbac_boundaries.py` | 学生 / 班委 / 辅导员 / 学业导师四身份跨模块越权边界、密码哈希隔离与行级隐私渗透核验 | **43/43 PASS** |
| **Gate 5** | `scripts/verify_api_workflows.py` | 全模块 CRUD、报销/请假/签到/评优全链路与 **Group 11 `PUT /api/auth/profile` 列级自更新闭环**（0 残留） | **39/39 PASS** |
| **Gate 6** | `scripts/backup_restore_verify.py` | **`3,626 KB` 真实 `mysqldump` 热备沙盒还原比对** + 嵌套 `SAVEPOINT` 灾难回滚 + **25/25 原生 RBAC 独立账号越权实测** | **3/3 PASS** |

---

### 5.5 课程设计总结与展望

本次《数据库系统原理课程设计》围绕 **深圳大学 · 人工智能学院 × 大数据系统计算技术国家工程实验室（BDSC） · 人工智能（IEEE荣誉班）2024–2026 三届共 171 名真实在籍学子与 58 名真实教职工（1 名专职辅导员 + 4 名班主任 + 53 名学业导师）** 的内部班级治理需求，完整走通了从**业务痛点调研与数据溯源 $\to$ 数据流图分析 $\to$ PowerDesigner 16.7 `CDM / LDM / PDM` 三层规范建模与自动化零重叠校验 $\to$ BCNF 函数依赖数学证明 $\to$ MySQL 8.0 `v11.0.0` 2.3 万行多学期数据内核编程、`LATERAL + NO_BNL` 视图调优、15 题高阶 SQL、JSON CDC 哈希链审计、列级 RBAC 与热备/PITR/SAVEPOINT 灾备恢复 $\to$ FastAPI + Vue 3 生产级统一认证、四身份专属工作台与六大自动化实证门禁**的闭环工程实践：

1. **真实三届规模、零敏感学业成绩隐私设计与范式严谨性全面达标**：构建了 **22 个概念实体与 2 个带属性多对多关联（共 24 张 BCNF 物理表、257 列、总计 23,049 行跨 28 自然月多学期全非空记录、46 条外键且 0 孤儿记录、41 条 `CHECK` 约束）**，全面剔除个人敏感学业成绩与分数排名而改用 `milestone_count` 评价实绩，并完整建立 `fk_student_mentor` 导师配对及异动备注体系；三层 PowerDesigner 模型（CDM 24 节点 / LDM 24 节点 / PDM 29 节点）经自动化校验 **0 重叠、100% 跨层一致**。
2. **`v11.0.0` 数据库内核能力、执行计划跃迁、灾备体系与零死锁高并发治理深度融合**：将 `password_hash` 升级为 `VARCHAR(255)` 支持 PBKDF2-SHA256 加盐迭代哈希；通过 `SELECT ... FOR UPDATE` 悲观排他锁与统一锁序消除死锁（16 线程 ACID 压测 `5/5 PASS`，`522.4 ms`，`0` 死锁）；通过 `trg_before_activity_delete`、停用账号全路径 1644 拦截、候选人自投 1644 拦截、`trg_before_expense_claim_approve` 三重财务与防重审拦截、只追加流水保护以及 **4 个 `AFTER UPDATE` JSON CDC 防篡改审计触发器 + 529 条连续 SHA-256 哈希链** 保障三届专户（**`7,800.00 / 4,590.00 / 1,760.00` 元**）账目自洽与不可抵赖存证；通过 **12 个高频复合/覆盖索引**、**5 个显式列名视图（同库 A/B 实测 `v_mentor_mentee_overview` `36.1×` / `15.0×`、`Q10 STRAIGHT_JOIN` `35.0×`、`v_award_poll_leaderboard` `24.4×`）**、**5 个存储过程**、**3 个存储函数**、**1 个定时调度事件（`event_scheduler=ON`）**、**15 题 / 23 条高阶只读 SQL**、**`3,626 KB` 真实 `mysqldump` 沙盒还原与 `SAVEPOINT` 灾备体系** 及 **15/15 项沙盒回滚测试** 充分发挥了 MySQL 8.0 现代关系引擎的技术优势。
3. **生产级统一认证、四身份专属交互与全栈代码卫生闭环落地**：实现了基于 `SZU Wine #7A0C35 × Oxford Slate Navy #182F53` 克制编辑室美学的生产级统一身份登录、四身份专属工作台与 `CommandPalette` 跨表指令检索，后端保持零 `SELECT *`、单次聚合 CTE 与 SQL 层隐私下推，前端达成 `impeccable` 0 警告、`vite build` 零错零警、6/6 `v-html` XSS 清洗，并借助 `TriggerInterceptModal`、`LedgerAuditVerifyModal`、`PollIntegrityVerifyPanel`、`TranscriptVerifyModal` 原生可信验真弹窗与 Swagger `/docs` 内核实证接口将数据库内核机理转化为可复现、可验真的工程证据。未来可进一步对接校园统一身份认证（CAS/OAuth2）与电子发票税务直连验真接口，持续服务拔尖创新人才培养基层治理数字化升级。

---

## 参考文献

1. Abraham Silberschatz, Henry F. Korth, S. Sudarshan. *Database System Concepts (7th Edition)* [M]. New York: McGraw-Hill Education, 2019.
2. 王珊, 萨师煊. 数据库系统概论（第 6 版）[M]. 北京: 高等教育出版社, 2023.
3. Oracle Corporation. *MySQL 8.0 Reference Manual: InnoDB Locking, Triggers, Stored Procedures, Window Functions, Backup & Recovery, and Access Control* [EB/OL]. https://dev.mysql.com/doc/refman/8.0/en/, 2026.
4. SAP SE. *SAP PowerDesigner 16.7 Data Modeling Guide (Conceptual, Logical, and Physical Data Models)* [EB/OL]. Walldorf: SAP Press, 2022.

---

## 附录：Lab 04 交付物与插图核验自查表

### （一）PowerDesigner `.emf` 矢量图与系统运行截图建议插槽清单

在将本报告排版导出为 Word / PDF 终稿前，建议按表 A-1 依次插入无损 `.emf` 矢量模型图与系统运行实拍截图（操作细节参见 [PowerDesigner操作与截图导出保姆级指南.md](./PowerDesigner操作与截图导出保姆级指南.md)）：

| 插图编号 | 建议插入章节位置 | 推荐图片来源 / 导出方式 | 截图与排版核验要点 |
| :---: | :--- | :--- | :--- |
| **图 2-5** | 第 2.3 节末（全局概念模型） | `models/IEEE_Class_Affairs_Platform.cdm` $\to$ `Export Image (.emf)` | 完整显示 22 实体 + 2 带属性 Merise 关联（24 节点 0 重叠）及 3 组 1:1 DominantRole |
| **图 3-1** | 第 3.1.2 节末（逻辑模型） | `models/IEEE_Class_Affairs_Platform.ldm` $\to$ `Export Image (.emf)` | 完整显示 24 逻辑实体与 46 条含 `RelationshipJoin` 逻辑联系（0 重叠） |
| **图 4-1** | 第 4.7 节末（物理模型总图） | `models/IEEE_Class_Affairs_Platform.pdm` $\to$ `Export Image (.emf)` | 完整显示 24 物理表 + 5 显式列视图（29 节点 0 重叠），另附 `View Properties -> Columns` 截图 |
| **图 4-2** | 第 4.8.4 节末（灾备与 RBAC 实测） | 终端运行 `python scripts/backup_restore_verify.py` 实测输出截图 | 清晰呈现 `3,626 KB` `mysqldump` 沙盒还原、24 表 23,049 行对账、`SAVEPOINT` 回滚及 `25/25` 原生 RBAC `PASS` |
| **图 5-1b** | 第 5.1 节末（四身份专属工作台） | 浏览器实拍（1920×1080）：登录页 + 学生/班委/辅导员/学业导师四视角工作台 + `CommandPalette` | 呈现真实实名认证界面、三届切换、学业导师名下学子台账与跨表指令面板，无任何测试快捷切角控件 |
| **图 5-2** | 第 5.2 / 5.3 节末（触发器拦截与可信验真） | 浏览器实拍：`TriggerInterceptModal`（1644 拦截）、`LedgerAuditVerifyModal`（529 CDC 验真）、`PollIntegrityVerifyPanel`、`TranscriptVerifyModal` 与 Swagger `/docs` | 现场呈现超预算 60 元 / 满员 1644 拦截弹窗、三届 `7,800 / 4,590 / 1,760` 元守恒验真与匿名投票凭证核验 |
| **图 5-3** | 第 5.4 节末（性能基准与并发压测） | 终端运行 `verify_db_integrity.py`（15/15）、`verify_concurrency_acid.py`（5/5）与 `benchmark_explain_v9.py`（21/21 + 4 组 A/B）截图 | 清晰展示 `0` 死锁、中位 `0.113 ms` 与 `36.1× / 15.0× / 35.0× / 24.4×` 四组同库提速实据 |

### （二）Lab 04 课程设计评分点与工程交付物核验自查表

| 评分维度（对照 Lab 04 指导书与选题 07 要求） | 对应报告章节与核心交付文件 | `v11.0.0` 实测闭环状态 |
| :--- | :--- | :---: |
| **1. 中英文摘要与需求/DFD/数据字典** | 报告摘要 + English Abstract + 第 1 章（Level-0 / Level-1 DFD、三角色权限矩阵、数据字典） | **已完成** |
| **2. 概念/逻辑/物理三层模型（CDM/LDM/PDM）** | 第 2–3、4.7 节；`models/IEEE_Class_Affairs_Platform.{cdm,ldm,pdm}`；`verify_pd_models.py` 0 重叠 | **已完成** |
| **3. 范式分析与 BCNF 严格证明** | 第 3.2 节（24 表 `1NF→2NF→3NF→BCNF` 逐级证明 + 6 组受控派生字段不变量证明） | **已完成** |
| **4. 物理建表、真实溯源数据与 12 复合索引** | 第 4.1–4.2 节；`database/01_schema_tables.sql`、`03_seed_realistic_data.sql`（23,049 行）；`DATA_SOURCES_AND_PROVENANCE.md` | **已完成** |
| **5. 高阶 SQL 查询与 `EXPLAIN ANALYZE` 调优** | 第 4.2–4.3、5.4 节；`database/04_advanced_queries_showcase.sql`（15 题 / 23 条只读查询）；`DB_QUERY_PERFORMANCE_REPORT.md`（21 查询 + 4 组 A/B） | **已完成** |
| **6. 视图、触发器、存储过程、函数与定时事件** | 第 4.3–4.5 节；`database/02_views_triggers_procs.sql`（5 视图 / 15 触发器 / 5 过程 / 3 函数 / 1 定时事件 `event_scheduler=ON`） | **已完成** |
| **7. 数据库安全（RBAC 列级授权与防篡改审计）** | 第 4.4.3、4.6 节；3 类原生角色 + 529 条 SHA-256 JSON CDC 链；`verify_rbac_boundaries.py`（43/43）与原生账号 `25/25` 实测 | **已完成** |
| **8. 数据库备份、快照回滚与灾备恢复** | 第 4.8 节；`database/05_backup_recovery_and_rbac_demo.sql`、`scripts/snapshot_and_rollback.py`、`scripts/backup_restore_verify.py`（3/3，`3,626 KB` 还原） | **已完成** |
| **9. 全栈应用实现与六大自动化验收门禁** | 第 5 章；`backend/`（14,186 行）+ `frontend/`（四身份工作台）；`15/15` 沙盒 + `5/5` ACID + `43/43` RBAC + `39/39` API + `3/3` 备份还原 | **已完成** |
| **10. 仓库托管与 5 分钟演示视频交付** | `README.md` + `docs/5分钟系统展示视频_分镜脚本与逐字演讲稿.md`（答辩前完成 Gitee 仓推送与 `≤ 05:00` 实录视频导出） | **人工终审项** |
