-- 深圳大学人工智能学院（IEEE荣誉班）班级事务与活动管理平台
-- MySQL 8.0 备份恢复、事务 SAVEPOINT 灾备回滚与三角色 RBAC 安全隔离验收脚本
-- 文件位置：database/05_backup_recovery_and_rbac_demo.sql
-- 目标引擎：MySQL 8.0 / InnoDB / utf8mb4_0900_ai_ci（class_affairs_db）
-- 执行特性：自清洁、幂等可重复执行、零业务数据污染、零测试账号残留
-- 推荐执行：mysql --default-character-set=utf8mb4 -u root < database/05_backup_recovery_and_rbac_demo.sql
-- 自动化校验：python scripts/backup_restore_verify.py

SET NAMES utf8mb4;
USE class_affairs_db;

-- 第 1 部分：MySQL 8.0 持久性（双 1）、隔离级别、Binlog 与事件调度器参数自检
-- Lab 04 运维配置说明（建议写入 my.ini / my.cnf 的 [mysqld] 段持久化生效）：
--   innodb_flush_log_at_trx_commit = 1     -- 每次事务提交强刷 Redo Log，保障零丢失
--   sync_binlog                    = 1     -- 每次事务提交同步刷盘 Binlog，支持精确 PITR
--   binlog_format                  = ROW   -- 行级 Binlog，避免非确定性函数主从或回放偏差
--   transaction_isolation          = REPEATABLE-READ
--   event_scheduler                = ON    -- 开启定时事件调度线程，保障 evt_auto_close_expired_activities 自动运行
--
-- event_scheduler = ON 在线开启与核验方法（当 SHOW VARIABLES 显示 OFF 时执行）：
--   1. 在线开启（需 SUPER 或 SYSTEM_VARIABLES_ADMIN 权限）：
--      SET GLOBAL event_scheduler = ON;
--   2. 核验变量值与后台调度线程：
--      SHOW VARIABLES LIKE 'event_scheduler';
--      SHOW PROCESSLIST;  -- 确认存在 User = 'event_scheduler' 守护线程
--   3. 重启持久化：在 my.ini / my.cnf 的 [mysqld] 下配置 event_scheduler = ON。

SELECT '[1/5] MySQL 8.0 持久性、隔离级别与事件调度器基线自检' AS section_banner;

-- 1.1 标准 SHOW VARIABLES 参数核验（含双 1、Binlog、隔离级别与 event_scheduler）
SHOW VARIABLES WHERE Variable_name IN (
    'innodb_flush_log_at_trx_commit',
    'sync_binlog',
    'log_bin',
    'binlog_format',
    'transaction_isolation',
    'event_scheduler'
);

SHOW VARIABLES LIKE 'event_scheduler';

-- 1.2 关键运维基线合规性汇总判定
SELECT
    @@version                                                     AS mysql_version,
    @@innodb_flush_log_at_trx_commit                              AS innodb_flush_log_at_trx_commit,
    @@sync_binlog                                                 AS sync_binlog,
    IF(@@log_bin = 1, 'ON', 'OFF')                                AS log_bin_status,
    @@binlog_format                                               AS binlog_format,
    @@transaction_isolation                                       AS transaction_isolation,
    @@event_scheduler                                             AS event_scheduler,
    CASE
        WHEN @@innodb_flush_log_at_trx_commit = 1
         AND @@sync_binlog = 1
         AND @@event_scheduler = 'ON'
        THEN 'PASS (双1持久化 + 事件调度器就绪)'
        ELSE 'WARN (请检查双1持久化或执行 SET GLOBAL event_scheduler = ON)'
    END                                                           AS compliance_verdict;

-- 1.3 检查已注册定时事件元数据
SELECT
    EVENT_SCHEMA                                                  AS schema_name,
    EVENT_NAME                                                    AS event_name,
    STATUS                                                        AS event_status,
    INTERVAL_VALUE                                                AS interval_value,
    INTERVAL_FIELD                                                AS interval_unit,
    ON_COMPLETION                                                 AS on_completion,
    EVENT_COMMENT                                                 AS event_comment
FROM information_schema.EVENTS
WHERE EVENT_SCHEMA = 'class_affairs_db';

-- 1.4 当前库核心对象与三届班费专户基线快照（v12.0 基准：26 表 / 23,689 行 / 5 视图 / 23 触发器 / 8 过程 / 3 函数 / 1 事件 / 5 FULLTEXT / 4 生成列 / 848 CDC）
SELECT
    (SELECT COUNT(*) FROM information_schema.TABLES
      WHERE TABLE_SCHEMA = 'class_affairs_db' AND TABLE_TYPE = 'BASE TABLE')            AS base_table_count,
    (SELECT COUNT(*) FROM information_schema.VIEWS
      WHERE TABLE_SCHEMA = 'class_affairs_db')                                          AS view_count,
    (SELECT COUNT(*) FROM information_schema.TRIGGERS
      WHERE TRIGGER_SCHEMA = 'class_affairs_db')                                        AS trigger_count,
    (SELECT COUNT(*) FROM information_schema.ROUTINES
      WHERE ROUTINE_SCHEMA = 'class_affairs_db' AND ROUTINE_TYPE = 'PROCEDURE')         AS procedure_count,
    (SELECT COUNT(*) FROM information_schema.ROUTINES
      WHERE ROUTINE_SCHEMA = 'class_affairs_db' AND ROUTINE_TYPE = 'FUNCTION')          AS function_count,
    (SELECT COUNT(*) FROM information_schema.EVENTS
      WHERE EVENT_SCHEMA = 'class_affairs_db')                                          AS event_count,
    (SELECT COUNT(DISTINCT CONCAT(TABLE_NAME, '.', INDEX_NAME))
       FROM information_schema.STATISTICS
      WHERE TABLE_SCHEMA = 'class_affairs_db' AND INDEX_TYPE = 'FULLTEXT')              AS fulltext_index_count,
    (SELECT COUNT(*) FROM information_schema.COLUMNS
      WHERE TABLE_SCHEMA = 'class_affairs_db'
        AND (EXTRA LIKE '%VIRTUAL GENERATED%' OR EXTRA LIKE '%STORED GENERATED%'))      AS generated_col_count,
    (SELECT COUNT(*) FROM sys_audit_change_log)                                         AS cdc_audit_row_count;

SELECT
    cfa.account_id,
    ci.class_code,
    ci.class_name,
    cfa.total_income,
    cfa.total_expense,
    cfa.current_balance,
    ROUND(cfa.total_income - cfa.total_expense - cfa.current_balance, 2) AS balance_diff
FROM class_fund_account cfa
INNER JOIN class_info ci ON ci.class_id = cfa.class_id
ORDER BY cfa.account_id;

-- 第 2 部分：事务 SAVEPOINT 局部误操作灾难回滚演练（零数据污染）
-- 场景：同一事务中依次发生误更新 notice 标题（事故 A）与误删除 class_announcement（事故 B），
--       先通过内层 SAVEPOINT 局部回滚事故 B，再通过外层 SAVEPOINT 与 ROLLBACK 完整复原。
--       注：对 fund_transaction 的非法 UPDATE/DELETE 由只追加触发器（错误码 1644）直接拦截。

SELECT '[2/5] 事务 SAVEPOINT 局部误操作与灾难回滚演练' AS section_banner;

-- 2.1 记录演练前基线快照
SELECT notice_id, title
  INTO @orig_notice_id, @orig_notice_title
  FROM notice
 ORDER BY notice_id ASC
 LIMIT 1;

SELECT announcement_id, title
  INTO @orig_ann_id, @orig_ann_title
  FROM class_announcement
 ORDER BY announcement_id DESC
 LIMIT 1;

SELECT COUNT(*) INTO @orig_ann_count FROM class_announcement;

-- 2.2 开启显式事务并设置外层保存点
START TRANSACTION;
SAVEPOINT sp_before_disaster;

-- 事故 A：模拟误更新通知标题
UPDATE notice
   SET title = '[DISASTER_SIM] 误操作覆盖后的脏标题'
 WHERE notice_id = @orig_notice_id;

SELECT
    'STEP_A_AFTER_BAD_UPDATE' AS stage,
    notice_id,
    title                     AS current_title,
    @orig_notice_title        AS original_title
FROM notice
WHERE notice_id = @orig_notice_id;

-- 设置内层保存点，模拟事故 B：误删除最新班级公告
SAVEPOINT sp_before_accidental_delete;

DELETE FROM class_announcement
 WHERE announcement_id = @orig_ann_id;

SELECT
    'STEP_B_AFTER_BAD_DELETE'                    AS stage,
    COUNT(*)                                     AS current_ann_count,
    @orig_ann_count                              AS original_ann_count,
    (@orig_ann_count - COUNT(*))                 AS accidentally_deleted_rows
FROM class_announcement;

-- 2.3 局部精准回滚：仅撤销事故 B（误删），验证公告复原
ROLLBACK TO SAVEPOINT sp_before_accidental_delete;

SELECT
    'STEP_C_AFTER_PARTIAL_ROLLBACK'              AS stage,
    COUNT(*)                                     AS restored_ann_count,
    @orig_ann_count                              AS expected_ann_count,
    IF(COUNT(*) = @orig_ann_count, 'PASS', 'FAIL') AS ann_restore_check
FROM class_announcement;

-- 2.4 全局保存点回滚：撤销事故 A（误更新），释放保存点并安全退出事务
ROLLBACK TO SAVEPOINT sp_before_disaster;
RELEASE SAVEPOINT sp_before_disaster;
ROLLBACK;

-- 2.5 事务退出后零污染核验
SELECT
    'STEP_D_POST_ROLLBACK_AUDIT'                 AS stage,
    n.notice_id,
    IF(n.title = @orig_notice_title, 'PASS (标题 100% 复原)', 'FAIL') AS notice_check,
    IF((SELECT COUNT(*) FROM class_announcement) = @orig_ann_count
       AND EXISTS (
           SELECT 1 FROM class_announcement
            WHERE announcement_id = @orig_ann_id AND title = @orig_ann_title
       ),
       'PASS (公告 100% 复原)', 'FAIL')          AS announcement_check
FROM notice n
WHERE n.notice_id = @orig_notice_id;

-- 第 3 部分：三角色原生 MySQL RBAC 授权审计、列级敏感屏蔽与职责分离（SoD）
-- 分层控制：数据库层由 role_student / role_committee / role_teacher 强制执行表级、列级与例程最小权限；
--           应用层由 FastAPI JWT 与参数化 SQL 进一步执行行级本人隐私隔离。

SELECT '[3/5] 三角色原生 RBAC 权限矩阵与安全防线审计' AS section_banner;

-- 3.1 核验三类原生角色注册与继承边（role_committee 继承 role_student）
SELECT
    User          AS role_name,
    Host          AS role_host,
    account_locked
FROM mysql.user
WHERE User IN ('role_student', 'role_committee', 'role_teacher')
ORDER BY User;

SELECT
    FROM_USER     AS inherited_role,
    FROM_HOST     AS inherited_host,
    TO_USER       AS grantee_role,
    TO_HOST       AS grantee_host
FROM mysql.role_edges
WHERE FROM_USER IN ('role_student', 'role_committee', 'role_teacher')
   OR TO_USER   IN ('role_student', 'role_committee', 'role_teacher')
ORDER BY TO_USER, FROM_USER;

-- 3.2 输出三角色 SHOW GRANTS 权限明细
SHOW GRANTS FOR 'role_student'@'%';
SHOW GRANTS FOR 'role_committee'@'%';
SHOW GRANTS FOR 'role_teacher'@'%';

-- 3.3 敏感列屏蔽核验：严禁业务角色拥有 student / teacher 表级 SELECT 或 password_hash 列权限
SELECT
    'PASSWORD_HASH_ISOLATION_AUDIT' AS audit_item,
    (SELECT COUNT(*)
       FROM information_schema.COLUMN_PRIVILEGES
      WHERE TABLE_SCHEMA = 'class_affairs_db'
        AND GRANTEE IN ("'role_student'@'%'", "'role_committee'@'%'", "'role_teacher'@'%'")
        AND COLUMN_NAME = 'password_hash') AS direct_password_col_grants,
    (SELECT COUNT(*)
       FROM information_schema.TABLE_PRIVILEGES
      WHERE TABLE_SCHEMA = 'class_affairs_db'
        AND GRANTEE IN ("'role_student'@'%'", "'role_committee'@'%'", "'role_teacher'@'%'")
        AND TABLE_NAME IN ('student', 'teacher')
        AND PRIVILEGE_TYPE = 'SELECT')     AS table_level_user_select_grants,
    CASE
        WHEN (SELECT COUNT(*)
                FROM information_schema.COLUMN_PRIVILEGES
               WHERE TABLE_SCHEMA = 'class_affairs_db'
                 AND GRANTEE IN ("'role_student'@'%'", "'role_committee'@'%'", "'role_teacher'@'%'")
                 AND COLUMN_NAME = 'password_hash') = 0
         AND (SELECT COUNT(*)
                FROM information_schema.TABLE_PRIVILEGES
               WHERE TABLE_SCHEMA = 'class_affairs_db'
                 AND GRANTEE IN ("'role_student'@'%'", "'role_committee'@'%'", "'role_teacher'@'%'")
                 AND TABLE_NAME IN ('student', 'teacher')
                 AND PRIVILEGE_TYPE = 'SELECT') = 0
        THEN 'PASS (三角色均严格屏蔽 password_hash 列)'
        ELSE 'FAIL (检测到 password_hash 权限泄露)'
    END AS verdict;

-- 3.4 职责分离（SoD）核验：5 张核心审批与导师指导表的审定/纪要列 UPDATE 仅由 role_teacher 独占
SELECT
    GRANTEE,
    TABLE_NAME,
    GROUP_CONCAT(COLUMN_NAME ORDER BY COLUMN_NAME SEPARATOR ', ') AS updatable_columns
FROM information_schema.COLUMN_PRIVILEGES
WHERE TABLE_SCHEMA = 'class_affairs_db'
  AND PRIVILEGE_TYPE = 'UPDATE'
  AND TABLE_NAME IN ('fund_budget', 'expense_claim', 'leave_request', 'award_candidate', 'mentor_consultation')
  AND GRANTEE IN ("'role_student'@'%'", "'role_committee'@'%'", "'role_teacher'@'%'")
GROUP BY GRANTEE, TABLE_NAME
ORDER BY GRANTEE, TABLE_NAME;

SELECT
    'SOD_APPROVAL_AND_MENTOR_COLUMN_AUDIT' AS audit_item,
    (SELECT COUNT(*)
       FROM information_schema.COLUMN_PRIVILEGES
      WHERE TABLE_SCHEMA = 'class_affairs_db'
        AND PRIVILEGE_TYPE = 'UPDATE'
        AND GRANTEE IN ("'role_student'@'%'", "'role_committee'@'%'")
        AND COLUMN_NAME IN (
            'approver_id', 'approval_status', 'approval_comment', 'approved_at',
            'auditor_teacher_id', 'audit_status', 'audit_opinion', 'audited_at',
            'reviewer_teacher_id', 'review_comment', 'reviewed_at', 'return_confirm_by', 'return_channel',
            'qualify_status', 'review_remark',
            'consultation_status', 'meeting_location', 'mentor_minutes', 'follow_up_action', 'confirmed_at', 'completed_at'
        )) AS non_teacher_approval_col_grants,
    CASE
        WHEN (SELECT COUNT(*)
                FROM information_schema.COLUMN_PRIVILEGES
               WHERE TABLE_SCHEMA = 'class_affairs_db'
                 AND PRIVILEGE_TYPE = 'UPDATE'
                 AND GRANTEE IN ("'role_student'@'%'", "'role_committee'@'%'")
                 AND COLUMN_NAME IN (
                     'approver_id', 'approval_status', 'approval_comment', 'approved_at',
                     'auditor_teacher_id', 'audit_status', 'audit_opinion', 'audited_at',
                     'reviewer_teacher_id', 'review_comment', 'reviewed_at', 'return_confirm_by', 'return_channel',
                     'qualify_status', 'review_remark',
                     'consultation_status', 'meeting_location', 'mentor_minutes', 'follow_up_action', 'confirmed_at', 'completed_at'
                 )) = 0
        THEN 'PASS (审批列与导师指导纪要列写权由 role_teacher 严格独占，职责分离达标)'
        ELSE 'FAIL (检测到非教师角色拥有审批或导师纪要列写权)'
    END AS verdict;

-- 3.5 删除权限最小化审计：核心财务流水、审计链、学籍、审批单、候补与约谈表零 DELETE 授权
SELECT
    GRANTEE,
    TABLE_NAME,
    PRIVILEGE_TYPE
FROM information_schema.TABLE_PRIVILEGES
WHERE TABLE_SCHEMA = 'class_affairs_db'
  AND PRIVILEGE_TYPE = 'DELETE'
  AND GRANTEE IN ("'role_student'@'%'", "'role_committee'@'%'", "'role_teacher'@'%'")
ORDER BY GRANTEE, TABLE_NAME;

-- 3.6 v12.0 学生受控安全例程授权与核心列禁写核验
--     核验 role_student 可调用 sp_report_back_leave_safe / sp_promote_waitlist_safe，
--     且严格禁止直接 UPDATE leave_request.approval_status、mentor_consultation.mentor_minutes 或 DELETE 核心表
SELECT
    'V12_STUDENT_SAFE_PROC_AND_DENY_AUDIT' AS audit_item,
    (SELECT COUNT(*)
       FROM mysql.procs_priv
      WHERE Db = 'class_affairs_db'
        AND User = 'role_student'
        AND Routine_type = 'PROCEDURE'
        AND Routine_name IN ('sp_report_back_leave_safe', 'sp_promote_waitlist_safe')) AS student_v12_safe_proc_grants,
    (SELECT COUNT(*)
       FROM information_schema.COLUMN_PRIVILEGES
      WHERE TABLE_SCHEMA = 'class_affairs_db'
        AND GRANTEE = "'role_student'@'%'"
        AND PRIVILEGE_TYPE = 'UPDATE'
        AND (
            (TABLE_NAME = 'leave_request' AND COLUMN_NAME = 'approval_status')
            OR (TABLE_NAME = 'mentor_consultation' AND COLUMN_NAME = 'mentor_minutes')
        )) AS student_forbidden_col_updates,
    (SELECT COUNT(*)
       FROM information_schema.TABLE_PRIVILEGES
      WHERE TABLE_SCHEMA = 'class_affairs_db'
        AND GRANTEE = "'role_student'@'%'"
        AND PRIVILEGE_TYPE = 'DELETE') AS student_delete_grants,
    CASE
        WHEN (SELECT COUNT(*)
                FROM mysql.procs_priv
               WHERE Db = 'class_affairs_db'
                 AND User = 'role_student'
                 AND Routine_type = 'PROCEDURE'
                 AND Routine_name IN ('sp_report_back_leave_safe', 'sp_promote_waitlist_safe')) = 2
         AND (SELECT COUNT(*)
                FROM information_schema.COLUMN_PRIVILEGES
               WHERE TABLE_SCHEMA = 'class_affairs_db'
                 AND GRANTEE = "'role_student'@'%'"
                 AND PRIVILEGE_TYPE = 'UPDATE'
                 AND (
                     (TABLE_NAME = 'leave_request' AND COLUMN_NAME = 'approval_status')
                     OR (TABLE_NAME = 'mentor_consultation' AND COLUMN_NAME = 'mentor_minutes')
                 )) = 0
         AND (SELECT COUNT(*)
                FROM information_schema.TABLE_PRIVILEGES
               WHERE TABLE_SCHEMA = 'class_affairs_db'
                 AND GRANTEE = "'role_student'@'%'"
                 AND PRIVILEGE_TYPE = 'DELETE') = 0
        THEN 'PASS (role_student 受控例程放行 + approval_status/mentor_minutes/DELETE 严格封禁)'
        ELSE 'FAIL (role_student v12 权限边界存在异常)'
    END AS verdict;

-- 第 4 部分：CREATE USER ... DEFAULT ROLE 标准账号绑定示例（自清洁零残留）
-- 演示三类最小权限账号创建、默认角色激活与 USING <role> 展开权限核验，演练完毕立即清理。

SELECT '[4/5] CREATE USER ... DEFAULT ROLE 账号绑定与展开权限演练' AS section_banner;

DROP USER IF EXISTS
    'demo_stu_rbac'@'localhost',
    'demo_comm_rbac'@'localhost',
    'demo_tea_rbac'@'localhost';

CREATE USER 'demo_stu_rbac'@'localhost'
    IDENTIFIED BY 'DemoStu#RBAC2026!'
    DEFAULT ROLE 'role_student';

CREATE USER 'demo_comm_rbac'@'localhost'
    IDENTIFIED BY 'DemoComm#RBAC2026!'
    DEFAULT ROLE 'role_committee';

CREATE USER 'demo_tea_rbac'@'localhost'
    IDENTIFIED BY 'DemoTea#RBAC2026!'
    DEFAULT ROLE 'role_teacher';

FLUSH PRIVILEGES;

-- 4.1 核验默认角色绑定清单
SELECT
    USER              AS demo_account,
    HOST              AS account_host,
    DEFAULT_ROLE_USER AS bound_default_role
FROM mysql.default_roles
WHERE USER IN ('demo_stu_rbac', 'demo_comm_rbac', 'demo_tea_rbac')
ORDER BY USER;

-- 4.2 展开三类绑定账号在默认角色激活后的有效权限
SHOW GRANTS FOR 'demo_stu_rbac'@'localhost'  USING 'role_student';
SHOW GRANTS FOR 'demo_comm_rbac'@'localhost' USING 'role_committee';
SHOW GRANTS FOR 'demo_tea_rbac'@'localhost'  USING 'role_teacher';

-- 独立连库越权拦截预期（可在独立终端会话复现，并由 scripts/backup_restore_verify.py 自动化实测）：
--   1. demo_stu_rbac  : SELECT password_hash FROM class_affairs_db.student LIMIT 1; -> ERROR 1143 (列级屏蔽)
--   2. demo_stu_rbac  : SELECT * FROM class_affairs_db.award_vote LIMIT 1;           -> ERROR 1142 (票箱保密)
--   3. demo_stu_rbac  : UPDATE class_affairs_db.leave_request SET approval_status = 'APPROVED' WHERE leave_id = 7; -> ERROR 1143 (禁改审批态)
--   4. demo_stu_rbac  : UPDATE class_affairs_db.mentor_consultation SET mentor_minutes = '伪造纪要' WHERE consultation_id = 4; -> ERROR 1143 (禁改导师纪要)
--   5. demo_stu_rbac  : DELETE FROM class_affairs_db.leave_request WHERE leave_id = -1; -> ERROR 1142 (学生零删除)
--   6. demo_stu_rbac  : CALL class_affairs_db.sp_promote_waitlist_safe(5, @s, @w); / CALL sp_report_back_leave_safe(...); -> ALLOWED (受控安全例程)
--   7. demo_comm_rbac : UPDATE class_affairs_db.fund_budget SET approval_status = 'APPROVED' WHERE budget_id = 1; -> ERROR 1142 (职责分离)
--   8. demo_tea_rbac  : DELETE FROM class_affairs_db.fund_transaction WHERE trans_id = 1; -> ERROR 1142 (账本禁删)

-- 4.3 演练结束立即清理临时演示账号，确保 mysql.user 零残留
DROP USER IF EXISTS
    'demo_stu_rbac'@'localhost',
    'demo_comm_rbac'@'localhost',
    'demo_tea_rbac'@'localhost';
FLUSH PRIVILEGES;

SELECT
    'DEMO_USER_CLEANUP_AUDIT' AS audit_item,
    COUNT(*)                  AS residual_demo_users,
    IF(COUNT(*) = 0, 'PASS (临时演示账号已彻底清理，零残留)', 'FAIL') AS verdict
FROM mysql.user
WHERE User IN ('demo_stu_rbac', 'demo_comm_rbac', 'demo_tea_rbac');

-- 第 5 部分：跨平台备份、单表急备、PITR 时间点恢复与自动化验真命令模板
-- 说明：命令均不含任何本机绝对路径，默认已将 mysql / mysqldump / mysqlbinlog 加入 PATH，
--       并通过环境变量 MYSQL_PWD 或 DB_PASSWORD 传递口令。
--
-- [SOP-1] 逻辑全库一致热备（InnoDB MVCC 零锁表快照 + 完整例程/触发器/事件）
--   mysqldump --host=127.0.0.1 --port=3306 --user=root \
--     --default-character-set=utf8mb4 \
--     --single-transaction --routines --triggers --events \
--     --hex-blob --set-gtid-purged=OFF \
--     --databases class_affairs_db > backup_class_affairs_full.sql
--
-- [SOP-2] 核心单表（账本与审计链）紧急备份
--   mysqldump --host=127.0.0.1 --port=3306 --user=root \
--     --default-character-set=utf8mb4 \
--     --single-transaction --hex-blob --set-gtid-purged=OFF --no-create-db \
--     class_affairs_db class_fund_account fund_budget expense_claim \
--     fund_transaction sys_audit_change_log > backup_finance_audit_urgent.sql
--
-- [SOP-3] 全库逻辑还原
--   mysql --host=127.0.0.1 --port=3306 --user=root \
--     --default-character-set=utf8mb4 < backup_class_affairs_full.sql
--
-- [SOP-4] 基于 Binlog 的时间点恢复（PITR：先还原最近全备，再重放事故前增量日志）
--   -- 定位当前 Binlog 文件与位点：SHOW BINARY LOGS; SHOW MASTER STATUS;
--   mysqlbinlog --no-defaults \
--     --database=class_affairs_db \
--     --start-datetime="2026-12-20 00:00:00" \
--     --stop-datetime="2026-12-20 13:59:59" \
--     binlog.000001 | mysql --host=127.0.0.1 --port=3306 --user=root \
--       --default-character-set=utf8mb4
--
-- [SOP-5] 一体化版本快照与自动化备份还原验真套件
--   python scripts/snapshot_and_rollback.py snapshot --tag v12.0.0 --note "阶段封板快照"
--   python scripts/snapshot_and_rollback.py list
--   python scripts/snapshot_and_rollback.py rollback --tag v12.0.0
--   python scripts/backup_restore_verify.py

SELECT '[5/5] 05_backup_recovery_and_rbac_demo.sql 全量演练完成（零报错 / 零残留）' AS section_banner;
