# SAP PowerDesigner 16.7 操作、模型核验与高清截图导出保姆级指南（v11.0.0）

> **适用项目**：《深圳大学人工智能（IEEE荣誉班）班级事务与活动管理平台》（2026 数据库课程设计 · **v11.0.0** · 覆盖 **3 届** 2024–2026 级 IEEE 荣誉班，全量实测数据 **17,769 行**、**171 名真实学生**、**58 名教职工**、**400 条 CDC 审计链**）  
> **配套模型目录**：`<repo>/models/`（核心文件：`<repo>/models/IEEE_Class_Affairs_Platform.cdm` / `.ldm` / `.pdm`）  
> **MySQL 8.0 内核脚本目录**：`<repo>/database/`（`01_schema_tables.sql`、`02_views_triggers_procs.sql`、`04_advanced_queries_showcase.sql`、`05_backup_recovery_and_rbac_demo.sql`）  
> **自动化校验命令**：`python models/verify_pd_models.py`  
> **配套安装包参考路径**：`<下载目录>/PowerDesigner16x64_Evaluation.exe`（SAP 官方 64 位评估版）  
> **指南目标**：即使你此前**从未打开过 PowerDesigner**，按照本手册从上往下一步步点击，也能在 **15 分钟内** 熟练完成软件安装、三层模型（`.cdm` / `.ldm` / `.pdm`）检视、实验指导书 4 大防坑开关核验、`Check Model (F4)` 零报错检查、自动化校验 `python models/verify_pd_models.py` 验真、Word 印刷级 `.emf` 矢量图导出，以及清晰区分 **PDM 模型对象** 与 **MySQL 8.0 内核脚本对象** 完成答辩现场 `Ctrl + G` 与运行截图演示！

---

## 目录

1. [一、零基础 5 分钟安装 PowerDesigner 16.7](#一零基础-5-分钟安装-powerdesigner-167)
2. [二、一键打开并检视本项目交付的三层原生模型文件](#二一键打开并检视本项目交付的三层原生模型文件)
3. [三、实验指导书（Lab 04）四大核心防坑开关核验手册（答辩必考！）](#三实验指导书lab-04四大核心防坑开关核验手册答辩必考)
4. [四、PDM 模型对象（视图 / 复合索引）与 MySQL 8.0 内核脚本（触发器 / 存储过程 / 函数 / 事件 / RBAC）分工查看指南](#四pdm-模型对象视图--复合索引与-mysql-80-内核脚本触发器--存储过程--函数--事件--rbac分工查看指南)
5. [五、运行 `Check Model (F4)` 模型完整性校验与截图规范](#五运行-check-model-f4-模型完整性校验与截图规范)
6. [六、答辩加分项：现场演示 `CDM → LDM → PDM` 正向转换与 `Ctrl+G` 生成 UTF-8 SQL](#六答辩加分项现场演示-cdm--ldm--pdm-正向转换与-ctrlg-生成-utf-8-sql)
7. [七、导出超清无损矢量 E-R 图与内核对象截图插入 Word 报告的黄金技巧](#七导出超清无损矢量-e-r-图与内核对象截图插入-word-报告的黄金技巧)
8. [八、PowerDesigner 常见踩坑与排障速查表（对照 Lab 04 第 5 节）](#八powerdesigner-常见踩坑与排障速查表对照-lab-04-第-5-节)

---

```mermaid
flowchart LR
    Install["Step 1: 安装 PD 16.7 (Evaluation 试用模式)"]
    Open["Step 2: 打开 <repo>/models/ 下 CDM / LDM / PDM"]
    Verify["Step 3: 核验指导书 4 大防坑开关与 1:1 主导端"]
    Check["Step 4: 按 F4 运行 Check Model + verify_pd_models.py"]
    ExportImg["Step 5: Edit -> Export Image 导出 EMF 矢量图插报告"]
    GenSQL["Step 6: Ctrl + G 导出表/视图 DDL + MySQL 8.0 脚本验真"]

    Install --> Open --> Verify --> Check --> ExportImg --> GenSQL
```

---

## 一、零基础 5 分钟安装 PowerDesigner 16.7

使用 SAP 官方 64 位评估版安装程序（`PowerDesigner16x64_Evaluation.exe`），无需任何第三方破解补丁，即可完整使用课程设计所需的全部三层建模、校验与 SQL 导出功能。

### 1.1 逐步安装流程
1. 打开 Windows 文件资源管理器，定位到已下载的官方安装包：
   `<下载目录>/PowerDesigner16x64_Evaluation.exe`
2. **右键以管理员身份运行**（`Run as administrator`），等待自解压进度条走完，弹出 SAP PowerDesigner 16.x Setup 向导窗口，点击 **`Next >`**。
3. **许可协议（License Agreement）**：
   - 在国家/地区下拉框（Country or Region）中选择 `China`（或 `People's Republic of China` / `Any`）；
   - 点选 **`I AGREE to the terms of the SAP license...`**，点击 **`Next >`**。
4. **安装路径（Destination Folder）**：
   - 保持默认路径 `C:\Program Files\SAP\PowerDesigner 16`（或修改到空间充足的盘符，路径尽量纯英文），点击 **`Next >`**。
5. **功能组件勾选（Select Features）—— 关键一步！**
   - 确保勾选以下核心组件（默认基本已勾选，核对一遍更稳妥）：
     - `[x] General Components`
     - `[x] Notation`（包含 `E/R + Merise` 表示法支持）
     - `[x] Conceptual Data Model (CDM)`
     - `[x] Logical Data Model (LDM)`
     - `[x] Physical Data Model (PDM)` -> 展开 `DBMS` 确认勾选了 **`MySQL 5.0`** 与 **`ANSI`**
   - 点击 **`Next >`**。
6. **用户配置文件（Select Profiles）**：保持默认（或勾选 `Data Architect` / `Database Administrator`），一直点击 **`Next >`** 直至点击 **`Install`** 开始安装（约需 1～2 分钟），最后点击 **`Finish`**。

### 1.2 首次启动与试用激活确认
1. 在开始菜单搜索并打开 **`PowerDesigner`**。
2. 首次启动若弹出 **Welcome / License Configuration** 提示框，直接选择 **`Evaluate PowerDesigner (Trial)`**（免费评估试用模式，自带完整功能），点击 **`OK`** 进入主界面。
3. **认识四大核心工作区**（后面每一步都会用到）：
   - **左侧 `Object Browser`（对象浏览器树）**：管理当前打开的 `Workspace` 以及 `.cdm`、`.ldm`、`.pdm` 模型下的所有实体、表、联系、外键、索引与视图；
   - **中间主画布（Diagram Canvas）**：可视化查看和拖拽 E-R 图与物理表/视图网格（按住 **`Ctrl` + 鼠标滚轮** 可自由无级缩放画布！按住空格或滚轮中键可平移画布）；
   - **右侧 `Toolbox / Palette`（绘图工具箱）**：包含指针（Pointer）、实体（Entity/Table）、联系（Relationship/Reference）、多对多关联（Association）、视图（View）等建模图标；
   - **底部 `Output`（输出日志面板）**：显示 `Check Model (F4)` 校验结果与 `Ctrl + G` SQL 生成日志。

---

## 二、一键打开并检视本项目交付的三层原生模型文件

本项目已在 `<repo>/models/` 目录下生成好网格排布整齐、主外键与索引视图齐全的 `v11.0.0` 三层原生模型文件。请按以下方式一次性挂载进同一个工作空间（Workspace），方便答辩时一键切换展示：

### 2.1 在同一 Workspace 中同时加载三层模型
1. 点击顶部菜单栏 **`File -> Open...`**（快捷键 `Ctrl + O`）。
2. 浏览进入项目模型目录：`<repo>/models/`。
3. 依次选中并打开以下 **3 个核心模型文件**（每打开一个，左侧 `Workspace` 树下就会多出一个模型根节点）：

| 模型层级 | 相对路径文件名 | 核心内容与精确指标（v11.0.0，答辩口径与校验器 100% 一致） |
| :--- | :--- | :--- |
| **第一层：概念数据模型 (CDM)** | `<repo>/models/IEEE_Class_Affairs_Platform.cdm` | 严格采用 **`E/R + Merise`** 表示法：**22 个业务实体**（21 核心业务实体 + `sys_audit_change_log`）+ **2 个圆角框多对多带属性关联**（`notice_read` 必读回执、`fee_payment` 班费缴纳）+ **3 组带 `Dominant Role` 的 1:1 联系** + **39 条 1:N 联系**（含 `fk_student_mentor` 导师指导联系），画布 **24 框两两 0 重叠** |
| **第二层：逻辑数据模型 (LDM)** | `<repo>/models/IEEE_Class_Affairs_Platform.ldm` | 独立于具体 DBMS 的关系逻辑层：**24 个规范化逻辑实体**（2 个 M:N 关联已展开为双外键联合主标识符实体）+ **46 条含 `RelationshipJoin` 的逻辑联系**，全部满足 **3NF / BCNF**，画布 **24 框两两 0 重叠** |
| **第三层：物理数据模型 (PDM)** | `<repo>/models/IEEE_Class_Affairs_Platform.pdm` | 面向 MySQL 物理实现层：**24 张 BCNF 物理表（共 257 列**，含 `award_candidate.milestone_count` 与 `student.mentor_teacher_id` / `mentor_remark`，**零敏感学业指标字段**）+ **46 条唯一命名外键引用**（含 `fk_student_mentor`）+ **12 个复合索引** + **5 个显式列名视图（共 120 列，含 `v_mentor_mentee_overview`）**，画布 **29 框（24 表 + 5 视图）两两 0 重叠** |

> [!NOTE]
> **PDM 模型与 MySQL 8.0 生产脚本的职责边界（Lab 04 §3.2 / §4.5 规范）**：  
> PowerDesigner 16.7 的 `.cdm / .ldm / .pdm` 专注完成 **24 张 BCNF 表（257 列）、46 条外键、12 个复合索引与 5 个视图（120 列）** 的三层结构建模与 `.emf` 矢量图导出（PDM 中 `o:Trigger = 0, o:Procedure = 0`）；而 MySQL 8.0 专属的 **41 条表级生效 `CHECK` 约束、15 个触发器、5 个存储过程、3 个存储函数、1 个定时事件与 3 类 RBAC 角色**，以及覆盖 **3 届 IEEE 荣誉班（17,769 行、171 名真实学生、58 名教职工、400 条 CDC 审计链）** 的真实业务数据集，统一由 `<repo>/database/` 下的 MySQL 8.0 升级脚本维护与实跑验证。

> [!TIP]
> **画布最佳浏览手势**：打开任一模型后，**切勿随意点击 `Symbol -> Auto-Layout...` 确认按钮**以免打乱已通过零重叠算法排好的网格布局；直接按快捷键 **`Ctrl + Shift + N`**（或点击工具栏放大镜 **`Show Entire View`** 图标）即可一键自适应居中铺满屏幕！若发现 PDM 表框里没显示字段的数据类型，请打开 **`Tools -> Display Preferences...`** → 左侧选 `Table` → 右侧勾选 **`Columns`**、**`Data Type`** 与 **`Key Indicators (PK/FK)`**，点击 `OK` 并选 `Set As Default`。

---

## 三、实验指导书（Lab 04）四大核心防坑开关核验手册（答辩必考！）

在英文实验指导书 `Lab 04, Database Design Lab Guide (English).docx` 中，专门强调了新手使用 PowerDesigner 最容易踩坑、也是评委老师检查模型规范性最爱抽问的 **4 个关键配置开关**。下面手把手教你在哪里打开查看、验证截图：

---

### 防坑开关 ①：启用 `E/R + Merise` 表示法（解锁带属性多对多关联 `Association`）

- **为什么要设这个开关？**  
  PowerDesigner 默认的经典 `Entity/Relationship` 表示法中，多对多联系线（`Many-many`）上**无法挂载自己的业务属性**（例如“学生缴纳班费 `fee_payment`”自身的 `paid_amount`、`pay_channel`、`paid_at`，以及“通知已读回执 `notice_read`”自身的 `read_time`、`confirm_remark`）。只有切换为 **`E/R + Merise`** 表示法，右侧工具箱才会出现圆角胶囊形的 **`Association`** 与 **`Association Link`** 工具！
- **在哪里查看验证（CDM 界面）？**
  1. 在左侧树双击激活 `IEEE_Class_Affairs_Platform`（CDM 图）；
  2. 点击顶部菜单栏：**`Tools -> Model Options...`**；
  3. 在左侧目录选择 **`Model Settings`**，查看右侧 **`Notation`** 下拉框：确认已选中 **`E/R + Merise`**！
- **补充（LDM 界面表示法切换）**：
  - 指导书 `4.2 Convert CDM to LDM` 指出：CDM 默认转出的 LDM 采用 `Barker` 表示法（把连接线画进框内）。在 LDM 窗口打开 **`Tools -> Model Options... -> Model Settings -> Notation`**，将其设为最直观熟悉的 **`Entity/Relationship`** 即可。

---

### 防坑开关 ②：取消勾选 `Name to Code mirroring`（解除中英文名称强绑定覆盖）

- **为什么要设这个开关？**  
  默认情况下，当你在实体或字段的 `Name` 栏输入中文名称（例如输入 `班级基础信息`）时，PowerDesigner 会自动把后面的 `Code`（将来导出 SQL 的物理表名/字段名！）也同步改成中文 `班级基础信息`，导致生成的 `CREATE TABLE 班级基础信息` 不符合英文蛇形命名工程规范！关闭镜像后，`Name` 可以优雅展示中文业务含义，而 `Code` 独立保持纯英文 `class_info`。
- **在哪里查看验证（全局通用设置）？**
  1. 点击顶部菜单栏：**`Tools -> General Options...`**；
  2. 在左侧树点击 **`Dialog`**；
  3. 查看右侧中部复选框 **`Name to Code mirroring`**：确认处于 **未勾选（Unchecked `☐`）** 状态！若你刚新装完软件发现它是勾上的，**请立即取消勾选并点击 `OK`**！

---

### 防坑开关 ③：取消勾选 `Unique code`（允许不同实体拥有同名字段如 `created_at` / `title`）

- **为什么要设这个开关？**  
  这是 PowerDesigner 新手崩溃率第 1 名的大坑！在默认勾选 `Unique code`（数据项全局编码唯一）的情况下，PowerDesigner 认为全图所有名字叫 `created_at` 或 `status` 或 `title` 的属性都是同一个全局 `Data Item`。一旦你在 `notice` 表把 `title` 改成 `VARCHAR(150)`，`activity` 表的 `title` 会被悄悄连坐篡改，甚至 `Check Model` 会疯狂报 `Data Item code already exists` 错误！
- **在哪里查看验证（CDM / LDM 界面）？**
  1. 激活 CDM 模型窗口，点击顶部菜单栏：**`Tools -> Model Options...`**；
  2. 在左侧树展开 `Model Settings` 下方的 **`Data Item`**；
  3. 查看右侧 `Data item` 选项组：
     - 确认 **`Unique code`** 处于 **未勾选（`☐`）** 状态；
     - （如见 `Allow reuse` 选项，同样保持未勾选，确保每个实体的同名字段彼此物理隔离、互不串改）。

---

### 防坑开关 ④：配置 PDM 的 DBMS 定义使导出 SQL 包含 `CREATE VIEW` + 设置 `UTF-8` 编码

- **为什么要设这个开关？**  
  在 PowerDesigner 自带的 `MySQL 5.0` DBMS 配置文件中，默认 `View -> Create` 脚本模板经常为空或未激活，导致很多同学辛辛苦苦在 PDM 里画好了 **5 个视图**，最后按 `Ctrl + G` 导出 SQL 脚本时里面**一行 `CREATE VIEW` 都没有**！同时若不把脚本编码改为 `UTF-8`（默认常为 `ANSI / CP936`），在 MySQL 8.0 命令行或跨平台打开时中文 `COMMENT` 会全部变成乱码。
- **在哪里查看与配置验证（PDM 界面）？**
  1. 在左侧树双击激活 `IEEE_Class_Affairs_Platform`（PDM 图）；
  2. 点击顶部菜单栏：**`Database -> Edit Current DBMS...`**；
  3. 在弹出的 `DBMS Properties` 窗口左侧树依次展开：
     **`Script -> Objects -> View -> Create`**；
  4. 查看右侧底部 **`Value`** 大文本框，确认（若为空则粘贴填入）以下标准模板代码：
     ```sql
     create VIEW [%R%?[ if not exists]] %VIEW%
     as
     %SQL%
     ```
  5. 再点击左侧同级的 **`Script -> Objects -> View -> Drop`**，确认右侧 **`Value`** 文本框中填有：
     ```sql
     drop view if exists %VIEW%
     ```
     *(注：指导书原文示例写 `drop table if exists %VIEW%` 亦可，MySQL 8.0 中 `drop view if exists %VIEW%` 语义更严谨)*，点击 **`OK`** 保存。
  6. 当打开 **`Database -> Generate Database... (Ctrl + G)`** 时，切换到顶部的 **`Format`** 选项卡，查看最下方 **`Encoding`** 下拉框：务必选择 **`UTF-8`**！

---

### 附加必查项：核验 3 组 `1:1` 联系的 `Dominant role` 与导师指导联系 `fk_student_mentor`

指导书 `4.1 Step 8` 特别指出：1:1 联系必须指定 `Dominant role`，否则会在两张表双向生成外键死锁！
- **核验步骤**：在 **CDM** 画布中，双击连接 `student` 与 `committee_member` 的 `1:1` 联系线 → 切换到 **`Cardinalities`** 选项卡 → 查看下方 **`Dominant role`** 下拉框，即可看到已明确指定 **`student -> committee_member`** 为主导方向（同理可核验 `class_info -> class_fund_account` 与 `activity -> activity_summary`）；同时可查看 `teacher` 与 `student` 之间的第 39 条 `1:N` 联系 **`fk_student_mentor`**（学业导师指导关系）。

---

## 四、PDM 模型对象（视图 / 复合索引）与 MySQL 8.0 内核脚本（触发器 / 存储过程 / 函数 / 事件 / RBAC）分工查看指南

> [!IMPORTANT]
> **切勿在 PDM 对象树中寻找不存在的 `Triggers` / `Procedures` 节点！**  
> 本项目的 `<repo>/models/IEEE_Class_Affairs_Platform.pdm` 实测建模范围为 **24 张 BCNF 表（257 列）+ 46 条外键 + 12 个复合索引 + 5 个显式列视图（120 列）**，不包含 `o:Trigger` 与 `o:Procedure` 节点（`o:Trigger = 0, o:Procedure = 0`）。遵循实验指导书 **Lab 04 §3.2 与 §4.5** 规范，MySQL 8.0 的 **41 条 `CHECK` 约束、15 个触发器、5 个存储过程、3 个存储函数、1 个定时事件与 3 类 RBAC 角色** 均在 `<repo>/database/` 升级脚本中独立维护，并通过 MySQL 8.0 实库执行与元数据查询完成展示和截图！

答辩时如果评委老师要求查看各类数据库对象，请严格按照下表分工路径展示，既专业又零翻车：

### 4.1 在 PowerDesigner 16.7 PDM 中直接查看的对象

| 要展示的 PDM 模型对象 | 在 PowerDesigner PDM 中的精确打开路径 | 核心看点讲解提示 |
| :--- | :--- | :--- |
| **1. 24 张 BCNF 物理表与 46 条外键** | 在左侧 `Object Browser` 展开 PDM 下的 **`Tables`**（24 张表，257 列）与 **`References`**（46 条唯一命名 `fk_*` 外键） | 展示三届 IEEE 荣誉班共享实体架构、`student.mentor_teacher_id` 导师外键 `fk_student_mentor`、`award_candidate.milestone_count` 实绩项数（零敏感学业指标字段）以及 `sys_audit_change_log` 防篡改审计日志表 |
| **2. 5 个业务视图 (`Views`，共 120 列)** | 在左侧 `Object Browser` 展开 PDM 下的 **`Views`** 文件夹（或在画布直接双击 `v_activity_overview`、`v_class_fund_transparency`、`v_notice_unread_tracker`、`v_award_poll_leaderboard`、`v_mentor_mentee_overview` 图标） | ① **`General` 页**：`Usage` 已设为 `Query only`（只读视图）；② **`SQL Query` 页**：全部显式声明列名、严禁 `SELECT *`（如 `v_award_poll_leaderboard` 含 `milestone_count` 实绩项数且零敏感学业指标列；`v_mentor_mentee_overview` 聚合导师与 3 届指导学生概览）；③ **`Columns` 页**：展示解析出的完整视图列清单（**5 视图合计 120 列**） |
| **3. 12 个复合索引 (`Indexes`)** | 在画布双击打开对应表框 → 切换到顶部 **`Indexes`** 选项卡 → 双击目标索引左侧序号 → 点击 **`Columns`** 选项卡（示例表：`student`、`activity`、`fee_payment`、`expense_claim`、`fund_transaction`、`notice`、`leave_request`、`award_vote`、`sys_audit_change_log`） | 12 个复合索引严格按最左前缀与高频查询覆盖原则设计，包括：`idx_student_mentor_status_class_pts`、`idx_student_class_points_status`、`idx_activity_class_status_time`、`idx_activity_status_endtime`、`idx_fee_payment_batch_status`、`idx_expense_claim_bgt_status`、`idx_expense_claim_status_created`、`idx_fund_trans_acc_time_type`、`idx_notice_class_pin_level_pub`、`idx_leave_stu_status_act`、`idx_award_vote_voter_cand`、`idx_cdc_table_time` |

### 4.2 在 MySQL 8.0 脚本与 Workbench / CLI 中查看与截图的对象（Lab 04 §3.2 / §4.5）

| 要展示的 MySQL 8.0 内核对象 | 维护脚本与实库验证 / 截图路径 | 核心看点讲解提示 |
| :--- | :--- | :--- |
| **1. 41 条表级 `CHECK` 约束** | 查看 `<repo>/database/01_schema_tables.sql`，并在 MySQL 8.0 Workbench / CLI 运行 `SELECT TABLE_NAME, CONSTRAINT_NAME, CHECK_CLAUSE FROM information_schema.CHECK_CONSTRAINTS WHERE CONSTRAINT_SCHEMA = 'class_affairs_db';` | MySQL 8.0.16+ 原生强制生效（PowerDesigner 的 `MySQL 5.0` 模板不支持导出），兜底金额非负、时间先后、状态枚举、名额合法性等 41 项数据质量红线 |
| **2. 15 个强约束与 CDC 审计触发器** | 查看 `<repo>/database/02_views_triggers_procs.sql`，在 MySQL 8.0 运行 `SHOW TRIGGERS;` 与 `<repo>/database/04_advanced_queries_showcase.sql` / `05_backup_recovery_and_rbac_demo.sql` 实跑截图 | 展示 `trg_before_expense_claim_approve` 的 `BEFORE UPDATE` 三重预算红线校验与 `SIGNAL SQLSTATE '45000'`（错误码 `1644`）拦截、`trg_before_fund_trans_update/delete` 禁止篡改流水，以及 4 个 `trg_cdc_after_*_update` MySQL 原生 `SHA-256` 链式审计触发器（已实测沉淀 **400 条 CDC 审计链**） |
| **3. 5 个存储过程 / 3 个存储函数 / 1 个定时事件** | 查看 `<repo>/database/02_views_triggers_procs.sql`，在 MySQL 8.0 运行 `SHOW PROCEDURE STATUS WHERE Db = 'class_affairs_db';`、`SHOW FUNCTION STATUS WHERE Db = 'class_affairs_db';` 与 `SHOW EVENTS;` 实跑截图 | ① **5 个存储过程**：`sp_register_activity_safe`（`SELECT ... FOR UPDATE` 悲观行级排他锁防超卖）、`sp_settle_activity_attendance`（考勤结算自动联动 `leave_request` 公假免签）、`sp_confirm_fee_payment`、`sp_student_engagement_ranking`、`sp_auto_close_expired_activities`；② **3 个存储函数**：`fn_budget_remaining_quota`、`fn_notice_confirm_rate`、`fn_student_attendance_rate`；③ **1 个定时事件**：`evt_auto_close_expired_activities` |
| **4. 3 类 RBAC 角色与备份恢复验证** | 查看并实跑 `<repo>/database/05_backup_recovery_and_rbac_demo.sql`，在 MySQL 8.0 命令行 / Workbench 截取不同角色权限边界与 `EXPLAIN` / 审计验真结果 | 展示管理员、班委/财务、普通学生 3 类 RBAC 角色的最小权限隔离与脱敏视图访问控制，以及跨 3 届（17,769 行、171 学生、58 教职工）的数据完整性验真 |

---

## 五、运行 `Check Model (F4)` 模型完整性校验与截图规范

每次保存模型或导出报告截图前，运行官方 `Check Model` 并截下 **`0 error(s)`** 是证明模型工程质量最有力的铁证！

### 5.1 标准操作步骤
1. 在左侧树点击选中要检查的模型（依次对 `CDM`、`LDM`、`PDM` 执行），点击顶部菜单栏 **`Tools -> Check Model...`**（或直接按快捷键 **`F4`**）。
2. 在弹出的 `Check Model Parameters` 窗口中：
   - 保持核心结构完整性项勾选（如 `Entity` / `Table` 主键存在性、`Relationship` / `Reference` 外键一致性、唯一命名检查等）；
   - **实用防误报小贴士**：由于 PowerDesigner 16.7 内置的 `MySQL 5.0` 旧版静态解析器诞生早于 MySQL 8.0，若对视图 SQL 中包含的 MySQL 8.0 新语法（如 `RANK() OVER` 窗口函数、`WITH` CTE 等）做旧语法硬解析可能会产生无害的 `Warning`，属于正常现象；只需重点确保 **零结构性 Error（`0 error(s)`）**！
3. 点击 **`OK`** 运行校验。
4. 观察屏幕左下角 **`Output`** 面板最后一行输出：
   ```text
   TheConceptualModel / PhysicalDataModel check completed: 0 error(s), 0 warning(s).
   ```
5. 将画布与底部 `Output` 面板同框截图，插入 Word 报告作为模型合规性佐证！

### 5.2 自动化跨层与零重叠校验（`verify_pd_models.py`）

除 PowerDesigner 图形界面 `F4` 校验外，本项目在 `<repo>/models/verify_pd_models.py` 内置了三层模型自动化严苛校验脚本。在项目根目录执行：

```bash
python models/verify_pd_models.py
```

脚本将一次性自动核验并输出以下 `v11.0.0` 指标（全部 `100% PASS`）：
- **CDM**：`22` 实体 + `2` 带属性 Merise M:N 关联 + `3` 条 1:1 `DominantRole` + `39` 条 1:N 联系（含 `fk_student_mentor`），画布 **`24` 框**两两重叠数 = `0`；
- **LDM**：`24` 逻辑实体 + `46` 条含 `RelationshipJoin` 逻辑联系，画布 **`24` 框**两两重叠数 = `0`；
- **PDM**：`24` 张物理表（`257` 列，含 `milestone_count` 与 `mentor_teacher_id`）+ `46` 条 `fk_*` 外键 + **`12` 个复合索引** + **`5` 个显式列视图（`120` 视图列，含 `v_mentor_mentee_overview`）**，画布 **`29` 框（24 表 + 5 视图）**两两重叠数 = `0`（最小净间距 `11000`）；
- **SQL 跨层一致性与零敏感词断言**：与 `<repo>/database/01_schema_tables.sql` 及 `02_views_triggers_procs.sql` 逐表、逐列、逐外键、逐复合索引、逐视图 100% 对齐，且三层模型与脚本零敏感学业指标与遗留地名残留。

---

## 六、答辩加分项：现场演示 `CDM → LDM → PDM` 正向转换与 `Ctrl+G` 生成 UTF-8 SQL

如果老师在答辩现场要求演示“怎么从 CDM 转 LDM、再转 PDM、最后导出 SQL 脚本”，请按以下流程操作（**注意：演示时生成为新名称如 `_Demo`，保护原有排好版的正式文件不被覆盖！**）：

### 6.1 演示 `CDM → LDM` 自动转换
1. 激活 `IEEE_Class_Affairs_Platform.cdm` 窗口；
2. 点击顶部菜单 **`Tools -> Generate Logical Data Model...`**（快捷键 `Ctrl + Shift + L`）；
3. 选择 **`Generate new Logical Data Model`**：
   - `Name` 填：`IEEE_Class_Affairs_LDM_Demo`
   - `Code` 填：`ieee_class_affairs_ldm_demo`
4. 点击 **`OK`**！瞬间即可看到 `notice_read` 与 `fee_payment` 两个圆角多对多关联自动物化为拥有联合主标识符的标准逻辑实体！

### 6.2 演示 `LDM → PDM` 自动转换
1. 在刚生成的 LDM 窗口中，点击顶部菜单 **`Tools -> Generate Physical Data Model...`**（快捷键 `Ctrl + Shift + P`）；
2. 选择 **`Generate new Physical Data Model`**：
   - **`DBMS` 下拉框**：选择 **`MySQL 5.0`**（PowerDesigner 16.7 中兼容 MySQL 5.x/8.x 标准 DDL 的官方驱动）；
   - `Name` 填：`IEEE_Class_Affairs_PDM_Demo`；
   - `Code` 填：`ieee_class_affairs_pdm_demo`；
3. 点击 **`OK`**，24 张带完整主外键 `Reference` 的物理表瞬间生成！

### 6.3 演示 `PDM → SQL` 导出完整表与视图建库骨架（`Ctrl + G`）
1. 激活正式版 `IEEE_Class_Affairs_Platform.pdm` 窗口；
2. 点击顶部菜单 **`Database -> Generate Database...`**（快捷键 **`Ctrl + G`**）；
3. 逐页核对以下黄金参数设置：
   - **`General` 选项卡**：
     - `Directory`：选择临时演示目录（注意不要覆盖 `<repo>/database/01_schema_tables.sql` 手工精调的 MySQL 8.0 生产增强脚本，文件名可填 `pd_generated_preview.sql`）；
     - `Generation type`：点选 **`Script generation`**（仅生成脚本文件）；
     - 勾选 **`One file only`**（合并输出为单个 `.sql` 文件）；
     - 若需跳过缓慢复检，可按需勾选或取消 `Check model`。
   - **`Options` 选项卡**：确认 **`Table & Column`**（含 Primary key, Foreign key, Alternate key, Index）与 **`View`** 处于启用状态（*注：本项目 Trigger / Procedure / Function / Event 均按 Lab 04 §3.2 规范在 MySQL 8.0 脚本 `database/02_views_triggers_procs.sql` 中维护，PDM 中 `o:Trigger = 0, o:Procedure = 0`*）。
   - **`Format` 选项卡（必看！）**：
     - 最底部 **`Encoding`** 下拉框选择 **`UTF-8`**！
   - **`Selection` 选项卡**：点击子标签 **`Tables`**（24 张表）与 **`Views`**（5 个视图），分别点击左下角全选图标（Select All）。
   - **`Preview` 选项卡**：点击此页可直接向评委老师实时预览即将导出的 `CREATE TABLE`、`ALTER TABLE ... ADD CONSTRAINT fk_...`、`CREATE INDEX idx_...`、`CREATE VIEW` 等完整 DDL 代码！
4. 点击 **`OK`**，弹出 `Generated Files` 对话框，点击 **`Edit`** 即可直接打开生成的 UTF-8 `.sql` 脚本文件！

> [!IMPORTANT]
> **关于 PowerDesigner 导出脚本与 `<repo>/database/` 生产脚本的关系说明（答辩标准回答）**：  
> PowerDesigner 16.7 内置的 `MySQL 5.0` 模板受限于年代，不支持直接生成 MySQL 8.0 专属特性（如 `COLLATE utf8mb4_0900_ai_ci`、**41 条表级生效 `CHECK` 约束**、索引列级 `DESC` 降序修饰符、`SIGNAL SQLSTATE '45000'` 强约束触发器、`CREATE EVENT` 定时事件、`CREATE ROLE` 列级 RBAC 授权、`JSON` 与原生 `SHA2(..., 256)` CDC 审计链等）。  
> 因此，我们严格遵循实验指导书 **Lab 04 §3.2 / §4.5** 工程规范：**先通过 PowerDesigner `CDM → LDM → PDM` 严谨建出 24 张 BCNF 表（257 列）、46 条外键、12 个复合索引与 5 个显式视图（120 列）骨架并导出无损 `.emf` 矢量图，再在此基础上升级精炼为面向 MySQL 8.0 的生产级内核脚本 `<repo>/database/01_schema_tables.sql`、`02_views_triggers_procs.sql`（含 41 条 `CHECK`、15 个触发器、5 个存储过程、3 个存储函数、1 个定时事件）、`04_advanced_queries_showcase.sql` 与 `05_backup_recovery_and_rbac_demo.sql`（3 类 RBAC 角色与备份恢复验证）**，驱动 **3 届 IEEE 荣誉班全量实测数据集（17,769 行、171 名真实学生、58 名教职工、400 条 CDC 审计链）**，并通过 `python models/verify_pd_models.py` 验证跨层 100% 对齐！

---

## 七、导出超清无损矢量 E-R 图与内核对象截图插入 Word 报告的黄金技巧

本系统拥有多达 **24 张物理表与 5 个业务视图（PDM 画布共 29 框）**！如果直接用微信/QQ 截图工具在屏幕上截全景图贴进 Word，缩放到 A4 纸宽度后文字一定会糊成马赛克，严重拉低报告印象分。请务必使用 PowerDesigner 原生 **矢量图导出法**！

### 7.1 导出印刷级 `.emf` 矢量无损大图步骤
1. 打开要导出的模型图（如 `CDM`、`LDM` 或 `PDM`）。
2. 按 **`Ctrl + A`** 全选画布上的所有实体/表、视图和连线（如果只想导出某一个局部子域如“阳光班费财务子域”，只需用鼠标框选中那几张表即可——支持局部导出！）。
3. 点击顶部菜单栏：**`Edit -> Export Image...`**。
4. 在保存对话框中：
   - **`保存类型 (Save as type)`**：强烈首选 **`Windows Enhanced Metafile (*.emf)`**（备选 `Scalable Vector Graphics (*.svg)` 或高清 `*.png`）；
   - 输入清晰的文件名（如 `01_IEEE_Class_Affairs_CDM_Global.emf`），点击 **`保存`**。
5. 打开 Microsoft Word 课程设计报告，点击 **`插入 -> 图片 -> 此设备`**，插入刚才导出的 `.emf` 文件：
   - **印刷级效果**：把 Word 页面放大到 **`400%`** 或导出为 PDF 后无限放大，每一个字段名、`PK/FK` 标记和基数 `0,n` 依然是**激光印刷级锐利矢量边缘，零像素锯齿**！

### 7.2 推荐插入 Word 课程设计报告的 6 组标准配图清单

| 图序建议 | 截图 / 导出源 | 建议导出方式与取景范围（严禁去 PDM 找不存在的 Trigger/Procedure 节点） | 对应报告章节 |
| :---: | :--- | :--- | :--- |
| 图 1 | `<repo>/models/IEEE_Class_Affairs_Platform.cdm` | `Ctrl + A` 全景导出 `.emf`（展示 22 实体 + 2 组 Merise 圆角关联、24 框零重叠全貌） | 第 2.3 节 概念结构设计 |
| 图 2 | `<repo>/models/IEEE_Class_Affairs_Platform.cdm` | 双击 `fee_payment` 关联框及 `student—committee_member` 1:1 `Dominant role` 属性窗拼图 | 第 2.2 节 联系与多对多设计 |
| 图 3 | `<repo>/models/IEEE_Class_Affairs_Platform.ldm` | `Ctrl + A` 全景导出 `.emf`（展示 M:N 转换为联合主码后的 24 个逻辑实体与 46 条逻辑联系） | 第 3.1 节 逻辑结构设计 |
| 图 4 | `<repo>/models/IEEE_Class_Affairs_Platform.pdm` | `Ctrl + A` 全景导出 `.emf`（展示 24 张 BCNF 物理表、257 列、46 外键、12 复合索引与 5 视图，29 框零重叠完整物理蓝图） | 第 4.1 节 物理结构设计 |
| 图 5 | **PDM 视图页 + MySQL 8.0 实库截图组合** | ① 在 `IEEE_Class_Affairs_Platform.pdm` 打开 `v_award_poll_leaderboard`（含 `milestone_count`）与 `v_mentor_mentee_overview` 的 `SQL Query` / `Columns` 页截图；② 按 Lab 04 §3.2 / §4.5 规范，在 MySQL Workbench / CLI 截取 `<repo>/database/02_views_triggers_procs.sql`、`04_advanced_queries_showcase.sql` 与 `05_backup_recovery_and_rbac_demo.sql` 实跑结果（展示 `trg_before_expense_claim_approve` 拦截、15 触发器、5 存储过程、3 存储函数、1 定时事件、400 条 CDC 审计链与 3 类 RBAC 角色验真） | 第 4.3 / 4.4 节 内核对象设计 |
| 图 6 | `PDM` + `Output` 面板 + 终端校验输出 | 按 `F4` 运行 `Check Model` 显示 `0 error(s)` 与 `python models/verify_pd_models.py` 全绿校验（24 表 / 257 列 / 46 FK / 12 复合索引 / 5 视图 120 列 / 29 框零重叠）同框截图 | 第 4 章末 模型合规性验证 |

---

## 八、PowerDesigner 常见踩坑与排障速查表（对照 Lab 04 第 5 节）

如果你在自行调整或练习建模时遇到异常，直接对照下表 10 秒定位解决：

| 序号 | 常见异常现象 | 根本原因剖析 | 一键解决步骤 |
| :---: | :--- | :--- | :--- |
| 01 | CDM 转 LDM/PDM 后**少了一两个实体/表** | 对应实体的 `Generate` 复选框被意外取消勾选 | 在 CDM 中双击缺失的实体 → `General` 选项卡 → 勾选右下角的 **`Generate`** → 重新转换 |
| 02 | 左侧 `Object Browser` 里明明有某张表，但**主画布上看不到它** | 画布符号（Symbol）被误删，但底层模型对象仍在（切勿在画布重复新建同名表！） | 在主画布空白处点击右键 → 选择 **`Show Symbols...`** → 勾选隐藏的表名 → 点击 `OK` 立即重现 |
| 03 | PDM 表格框里**只显示字段名，不显示 `INT`、`VARCHAR` 数据类型** | 显示首选项未勾选数据类型列 | 点击 `Tools -> Display Preferences...` → 左侧选 `Table` → 勾选 `Data Type` 与 `Keys` → `OK` |
| 04 | 导出的 SQL 在 MySQL 执行报 **`Duplicate foreign key constraint name`** | 多对多关系或两条指向同一父表的联系使用了相同的 Relationship `Code` | 在 PDM 中双击重名的 `Reference` 连线，将其 `Code` 改为全局唯一外键名（如 `fk_budget_applicant` 与 `fk_budget_approver`） |
| 05 | 导出的 SQL 报 **`Duplicate key name`**（重复索引错误） | 某列既是主键又是外键（如 `fee_payment` 联合主外键）时自动生成了重名索引 | 双击该表 → `Indexes` 选项卡 → 删除多余重复的同列普通索引，保留主键与必要外键索引即可 |
| 06 | 视图的 `Columns` 选项卡里**空白一片没有字段** | 视图 `SQL Query` 里写了 `SELECT *` 或引用的表 `Code` 拼写不一致 | 将 `SELECT *` 替换为显式枚举的每一列名称，点击 `Apply` 即可自动解析出全部视图列 |
| 07 | 导出 SQL 用记事本或 Workbench 打开**中文注释全是问号/乱码** | `Generate Database` 默认使用了系统本地编码而非 UTF-8 | 按 `Ctrl + G` → 切换到 **`Format`** 选项卡 → 将 `Encoding` 改为 **`UTF-8`** 重新导出 |
| 08 | 在 PDM 树中**找不到 `Triggers` / `Procedures` 节点** | 本项目按 Lab 04 §3.2 规范将 MySQL 8.0 专属触发器、存储过程、函数、定时事件与 RBAC 维护在 `<repo>/database/02_views_triggers_procs.sql` 与 `05_backup_recovery_and_rbac_demo.sql`（PDM 中 `o:Trigger = 0, o:Procedure = 0`） | 无需在 PDM 中重复手工录入；直接查看 `<repo>/database/` 生产脚本并在 MySQL 8.0 Workbench / CLI 运行 `SHOW TRIGGERS;` / `SHOW PROCEDURE STATUS;` / `SHOW FUNCTION STATUS;` / `SHOW EVENTS;` 截图验证 |
