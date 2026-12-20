# 数据库历史演进补丁归档说明（`database/migrations/`）

本目录原有的多阶段增量迁移脚本（`day01_cdc_audit_chain_*.sql`、`day01b_szu_branding_*.sql`、`day01c_szu_production_copy_*.sql`、`day01d_authentic_szu_ai_data_*.sql`、`day01e_ieee_three_grades_real_roster_*.sql`）已完成历史使命，并统一移入 [`archive_legacy/`](./archive_legacy/) 子目录留档备查。

## 当前标准单次从零建库套件（Single-Pass Initialization Suite）

所有表结构扩展（含第 24 张防篡改 JSON CDC 审计链物理表 `sys_audit_change_log` 及 `student` 导师配对列）、14 个触发器（10 个业务强约束触发器 + 4 个 CDC 哈希链触发器）、4 个显式列名视图、4 个事务/分析型存储过程、3 类 RBAC 列级权限角色，以及深圳大学 2024–2026 级三届人工智能（IEEE荣誉班）共 171 名真实学子与 58 位教职工的基准数据，均已完整合并收敛至上级目录的三步幂等建库脚本中：

1. [`../01_schema_tables.sql`](../01_schema_tables.sql) —— 24 张 3NF/BCNF 物理表、主外键、检查约束与 7 个高频复合索引定义；
2. [`../02_views_triggers_procs.sql`](../02_views_triggers_procs.sql) —— 4 个透视视图、14 个触发器、4 个存储过程与 3 类 RBAC 数据库角色授权；
3. [`../03_seed_realistic_data.sql`](../03_seed_realistic_data.sql) —— 三届真实建制名册、官方考据场景活动、阳光班费恒等账本与 CDC 哈希链基准种子数据。

> **注意**：全新初始化或执行 `python database/verify_db_integrity.py` 时，仅需按 `01 -> 02 -> 03` 顺序单次导入上述三个主脚本，**无需**再重复运行 `archive_legacy/` 下的历史增量补丁。数据来源与逐表字段溯源详见 [`../../docs/DATA_SOURCES_AND_PROVENANCE.md`](../../docs/DATA_SOURCES_AND_PROVENANCE.md)。
