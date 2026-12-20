-- ============================================================================
-- 《IEEE 荣誉班班级事务与活动管理平台》Day 1 数据库内核演进迁移脚本（UP）
-- 文件名称：database/migrations/day01_cdc_audit_chain_up.sql
-- 目标引擎：MySQL 8.0.40 (InnoDB, utf8mb4_0900_ai_ci)
-- 数据库名：class_affairs_db
-- 演进内容：
--   1. 新增第 24 张物理表 sys_audit_change_log（防篡改 JSON CDC 审计哈希链）
--   2. 新增 4 个轻量级 AFTER UPDATE CDC 变更捕获触发器（与现有 10 触发器零冲突）：
--      - trg_cdc_after_budget_update    ON fund_budget
--      - trg_cdc_after_claim_update     ON expense_claim (FOLLOWS trg_after_expense_claim_approve)
--      - trg_cdc_after_leave_update     ON leave_request
--      - trg_cdc_after_candidate_update ON award_candidate
--   3. 幂等灌入 10 条 IEEE202401 班 2026-09 ~ 2026-12 高真实度历史 CDC 审计哈希链种子记录
-- 幂等特性：支持任意次数安全重复执行，不破坏原有 23 表数据及 ¥2,230.00 阳光班费恒等式
-- ============================================================================

SET NAMES utf8mb4;
USE class_affairs_db;

-- ============================================================================
-- 一、创建第 24 张物理表：防篡改 JSON CDC 审计哈希链表 (sys_audit_change_log)
-- ============================================================================

CREATE TABLE IF NOT EXISTS sys_audit_change_log (
    audit_id       BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT 'CDC审计日志自增主键ID',
    table_name     VARCHAR(64)     NOT NULL COMMENT '被捕获变更的源业务表名',
    record_pk      VARCHAR(64)     NOT NULL COMMENT '被捕获记录的主键值（字符串化）',
    operation_type ENUM('INSERT','UPDATE','DELETE') NOT NULL COMMENT 'DML操作类型：INSERT/UPDATE/DELETE',
    actor_desc     VARCHAR(100)    NOT NULL DEFAULT 'SYSTEM' COMMENT '操作责任人及角色描述',
    changed_fields JSON            NOT NULL COMMENT '本次变更涉及字段名JSON数组',
    old_row_json   JSON            DEFAULT NULL COMMENT '变更前关键字段快照镜像（JSON）',
    new_row_json   JSON            NOT NULL COMMENT '变更后关键字段快照镜像（JSON）',
    prev_hash      CHAR(64)        NOT NULL COMMENT '上一条审计日志的SHA-256哈希（创世首条为64个0）',
    entry_hash     CHAR(64)        NOT NULL COMMENT '当前条目防篡改SHA-256链式摘要',
    created_at     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '审计事件捕获时间戳',
    PRIMARY KEY (audit_id),
    UNIQUE KEY uk_cdc_entry_hash (entry_hash),
    INDEX idx_cdc_table_time (table_name, created_at DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='防篡改JSON CDC变更数据捕获审计哈希链表';

-- ============================================================================
-- 二、创建 4 个轻量级 AFTER UPDATE CDC 变更捕获触发器（幂等重建，不改动原有 10 触发器）
-- ============================================================================

DROP TRIGGER IF EXISTS trg_cdc_after_budget_update;
DROP TRIGGER IF EXISTS trg_cdc_after_claim_update;
DROP TRIGGER IF EXISTS trg_cdc_after_leave_update;
DROP TRIGGER IF EXISTS trg_cdc_after_candidate_update;

DELIMITER $$

-- ----------------------------------------------------------------------------
-- CDC 触发器 1：trg_cdc_after_budget_update ON fund_budget
-- 仅在 approval_status 发生变更时捕获（规避报销核销累加 used_amount 时的无关写入）
-- ----------------------------------------------------------------------------
CREATE TRIGGER trg_cdc_after_budget_update
AFTER UPDATE ON fund_budget
FOR EACH ROW
BEGIN
    DECLARE v_prev_hash CHAR(64) DEFAULT REPEAT('0', 64);
    DECLARE v_actor VARCHAR(100) DEFAULT 'SYSTEM';
    DECLARE v_changed JSON;
    DECLARE v_old_json JSON;
    DECLARE v_new_json JSON;
    DECLARE v_entry_hash CHAR(64);
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NOT (OLD.approval_status <=> NEW.approval_status) THEN
        -- 读取最新链尾哈希（加行锁确保并发追加链不断裂）
        SET v_not_found = 0;
        SELECT entry_hash
          INTO v_prev_hash
          FROM sys_audit_change_log
         ORDER BY audit_id DESC
         LIMIT 1
           FOR UPDATE;
        IF v_not_found = 1 THEN
            SET v_prev_hash = REPEAT('0', 64);
        END IF;

        -- 解析审批人名称
        IF NEW.approver_id IS NOT NULL THEN
            SET v_not_found = 0;
            SELECT CONCAT(real_name, '（指导教师）')
              INTO v_actor
              FROM teacher
             WHERE teacher_id = NEW.approver_id;
            IF v_not_found = 1 THEN
                SET v_actor = CONCAT('教师#', NEW.approver_id);
            END IF;
        END IF;

        -- 动态组装实际变更字段名数组
        SET v_changed = JSON_ARRAY('approval_status');
        IF NOT (OLD.approver_id <=> NEW.approver_id) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'approver_id');
        END IF;
        IF NOT (OLD.approval_comment <=> NEW.approval_comment) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'approval_comment');
        END IF;
        IF NOT (OLD.approved_at <=> NEW.approved_at) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'approved_at');
        END IF;

        SET v_old_json = JSON_OBJECT(
            'budget_id', OLD.budget_id,
            'budget_title', OLD.budget_title,
            'planned_amount', OLD.planned_amount,
            'used_amount', OLD.used_amount,
            'approval_status', OLD.approval_status,
            'approver_id', OLD.approver_id,
            'approval_comment', OLD.approval_comment
        );
        SET v_new_json = JSON_OBJECT(
            'budget_id', NEW.budget_id,
            'budget_title', NEW.budget_title,
            'planned_amount', NEW.planned_amount,
            'used_amount', NEW.used_amount,
            'approval_status', NEW.approval_status,
            'approver_id', NEW.approver_id,
            'approval_comment', NEW.approval_comment
        );

        SET v_entry_hash = SHA2(
            CONCAT(
                v_prev_hash, '|',
                'fund_budget', '|',
                CAST(NEW.budget_id AS CHAR), '|',
                'UPDATE', '|',
                CAST(v_new_json AS CHAR)
            ),
            256
        );

        INSERT INTO sys_audit_change_log (
            table_name, record_pk, operation_type, actor_desc,
            changed_fields, old_row_json, new_row_json,
            prev_hash, entry_hash, created_at
        ) VALUES (
            'fund_budget',
            CAST(NEW.budget_id AS CHAR),
            'UPDATE',
            v_actor,
            v_changed,
            v_old_json,
            v_new_json,
            v_prev_hash,
            v_entry_hash,
            COALESCE(NEW.approved_at, NOW())
        );
    END IF;
END$$

-- ----------------------------------------------------------------------------
-- CDC 触发器 2：trg_cdc_after_claim_update ON expense_claim
-- 显式 FOLLOWS trg_after_expense_claim_approve，保证账务核销流水落库后再追加审计链
-- ----------------------------------------------------------------------------
CREATE TRIGGER trg_cdc_after_claim_update
AFTER UPDATE ON expense_claim
FOR EACH ROW FOLLOWS trg_after_expense_claim_approve
BEGIN
    DECLARE v_prev_hash CHAR(64) DEFAULT REPEAT('0', 64);
    DECLARE v_actor VARCHAR(100) DEFAULT 'SYSTEM';
    DECLARE v_changed JSON;
    DECLARE v_old_json JSON;
    DECLARE v_new_json JSON;
    DECLARE v_entry_hash CHAR(64);
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NOT (OLD.audit_status <=> NEW.audit_status) THEN
        SET v_not_found = 0;
        SELECT entry_hash
          INTO v_prev_hash
          FROM sys_audit_change_log
         ORDER BY audit_id DESC
         LIMIT 1
           FOR UPDATE;
        IF v_not_found = 1 THEN
            SET v_prev_hash = REPEAT('0', 64);
        END IF;

        IF NEW.auditor_teacher_id IS NOT NULL THEN
            SET v_not_found = 0;
            SELECT CONCAT(real_name, '（财务终审教师）')
              INTO v_actor
              FROM teacher
             WHERE teacher_id = NEW.auditor_teacher_id;
            IF v_not_found = 1 THEN
                SET v_actor = CONCAT('教师#', NEW.auditor_teacher_id);
            END IF;
        END IF;

        SET v_changed = JSON_ARRAY('audit_status');
        IF NOT (OLD.auditor_teacher_id <=> NEW.auditor_teacher_id) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'auditor_teacher_id');
        END IF;
        IF NOT (OLD.audit_opinion <=> NEW.audit_opinion) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'audit_opinion');
        END IF;
        IF NOT (OLD.audited_at <=> NEW.audited_at) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'audited_at');
        END IF;

        SET v_old_json = JSON_OBJECT(
            'claim_id', OLD.claim_id,
            'claim_no', OLD.claim_no,
            'budget_id', OLD.budget_id,
            'claim_amount', OLD.claim_amount,
            'audit_status', OLD.audit_status,
            'auditor_teacher_id', OLD.auditor_teacher_id,
            'audit_opinion', OLD.audit_opinion
        );
        SET v_new_json = JSON_OBJECT(
            'claim_id', NEW.claim_id,
            'claim_no', NEW.claim_no,
            'budget_id', NEW.budget_id,
            'claim_amount', NEW.claim_amount,
            'audit_status', NEW.audit_status,
            'auditor_teacher_id', NEW.auditor_teacher_id,
            'audit_opinion', NEW.audit_opinion
        );

        SET v_entry_hash = SHA2(
            CONCAT(
                v_prev_hash, '|',
                'expense_claim', '|',
                CAST(NEW.claim_id AS CHAR), '|',
                'UPDATE', '|',
                CAST(v_new_json AS CHAR)
            ),
            256
        );

        INSERT INTO sys_audit_change_log (
            table_name, record_pk, operation_type, actor_desc,
            changed_fields, old_row_json, new_row_json,
            prev_hash, entry_hash, created_at
        ) VALUES (
            'expense_claim',
            CAST(NEW.claim_id AS CHAR),
            'UPDATE',
            v_actor,
            v_changed,
            v_old_json,
            v_new_json,
            v_prev_hash,
            v_entry_hash,
            COALESCE(NEW.audited_at, NOW())
        );
    END IF;
END$$

-- ----------------------------------------------------------------------------
-- CDC 触发器 3：trg_cdc_after_leave_update ON leave_request
-- 捕获请假审批（APPROVED/REJECTED）与返校销假（REPORTED_BACK）全状态迁移
-- ----------------------------------------------------------------------------
CREATE TRIGGER trg_cdc_after_leave_update
AFTER UPDATE ON leave_request
FOR EACH ROW
BEGIN
    DECLARE v_prev_hash CHAR(64) DEFAULT REPEAT('0', 64);
    DECLARE v_actor VARCHAR(100) DEFAULT 'SYSTEM';
    DECLARE v_changed JSON;
    DECLARE v_old_json JSON;
    DECLARE v_new_json JSON;
    DECLARE v_entry_hash CHAR(64);
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NOT (OLD.approval_status <=> NEW.approval_status) THEN
        SET v_not_found = 0;
        SELECT entry_hash
          INTO v_prev_hash
          FROM sys_audit_change_log
         ORDER BY audit_id DESC
         LIMIT 1
           FOR UPDATE;
        IF v_not_found = 1 THEN
            SET v_prev_hash = REPEAT('0', 64);
        END IF;

        IF NEW.approval_status = 'REPORTED_BACK' THEN
            SET v_not_found = 0;
            SELECT CONCAT(real_name, '（学生返校销假）')
              INTO v_actor
              FROM student
             WHERE student_id = NEW.student_id;
            IF v_not_found = 1 THEN
                SET v_actor = CONCAT('学生#', NEW.student_id);
            END IF;
        ELSEIF NEW.reviewer_teacher_id IS NOT NULL THEN
            SET v_not_found = 0;
            SELECT CONCAT(real_name, '（请假审批教师）')
              INTO v_actor
              FROM teacher
             WHERE teacher_id = NEW.reviewer_teacher_id;
            IF v_not_found = 1 THEN
                SET v_actor = CONCAT('教师#', NEW.reviewer_teacher_id);
            END IF;
        END IF;

        SET v_changed = JSON_ARRAY('approval_status');
        IF NOT (OLD.reviewer_teacher_id <=> NEW.reviewer_teacher_id) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'reviewer_teacher_id');
        END IF;
        IF NOT (OLD.review_comment <=> NEW.review_comment) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'review_comment');
        END IF;
        IF NOT (OLD.reviewed_at <=> NEW.reviewed_at) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'reviewed_at');
        END IF;
        IF NOT (OLD.report_back_time <=> NEW.report_back_time) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'report_back_time');
        END IF;

        SET v_old_json = JSON_OBJECT(
            'leave_id', OLD.leave_id,
            'leave_no', OLD.leave_no,
            'student_id', OLD.student_id,
            'leave_type', OLD.leave_type,
            'approval_status', OLD.approval_status,
            'reviewer_teacher_id', OLD.reviewer_teacher_id,
            'review_comment', OLD.review_comment
        );
        SET v_new_json = JSON_OBJECT(
            'leave_id', NEW.leave_id,
            'leave_no', NEW.leave_no,
            'student_id', NEW.student_id,
            'leave_type', NEW.leave_type,
            'approval_status', NEW.approval_status,
            'reviewer_teacher_id', NEW.reviewer_teacher_id,
            'review_comment', NEW.review_comment
        );

        SET v_entry_hash = SHA2(
            CONCAT(
                v_prev_hash, '|',
                'leave_request', '|',
                CAST(NEW.leave_id AS CHAR), '|',
                'UPDATE', '|',
                CAST(v_new_json AS CHAR)
            ),
            256
        );

        INSERT INTO sys_audit_change_log (
            table_name, record_pk, operation_type, actor_desc,
            changed_fields, old_row_json, new_row_json,
            prev_hash, entry_hash, created_at
        ) VALUES (
            'leave_request',
            CAST(NEW.leave_id AS CHAR),
            'UPDATE',
            v_actor,
            v_changed,
            v_old_json,
            v_new_json,
            v_prev_hash,
            v_entry_hash,
            COALESCE(NEW.report_back_time, NEW.reviewed_at, NOW())
        );
    END IF;
END$$

-- ----------------------------------------------------------------------------
-- CDC 触发器 4：trg_cdc_after_candidate_update ON award_candidate
-- 仅在 qualify_status 发生变更时捕获（规避正常民主投票 vote_count+1 的无关写入）
-- ----------------------------------------------------------------------------
CREATE TRIGGER trg_cdc_after_candidate_update
AFTER UPDATE ON award_candidate
FOR EACH ROW
BEGIN
    DECLARE v_prev_hash CHAR(64) DEFAULT REPEAT('0', 64);
    DECLARE v_actor VARCHAR(100) DEFAULT '评优评议监督组';
    DECLARE v_changed JSON;
    DECLARE v_old_json JSON;
    DECLARE v_new_json JSON;
    DECLARE v_entry_hash CHAR(64);
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NOT (OLD.qualify_status <=> NEW.qualify_status) THEN
        SET v_not_found = 0;
        SELECT entry_hash
          INTO v_prev_hash
          FROM sys_audit_change_log
         ORDER BY audit_id DESC
         LIMIT 1
           FOR UPDATE;
        IF v_not_found = 1 THEN
            SET v_prev_hash = REPEAT('0', 64);
        END IF;

        SET v_not_found = 0;
        SELECT CONCAT(t.real_name, '（评优监督教师）')
          INTO v_actor
          FROM award_poll ap
          JOIN teacher t ON t.teacher_id = ap.supervisor_teacher_id
         WHERE ap.poll_id = NEW.poll_id;
        IF v_not_found = 1 THEN
            SET v_actor = '评优评议监督组';
        END IF;

        SET v_changed = JSON_ARRAY('qualify_status');
        IF NOT (OLD.review_remark <=> NEW.review_remark) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'review_remark');
        END IF;

        SET v_old_json = JSON_OBJECT(
            'candidate_id', OLD.candidate_id,
            'poll_id', OLD.poll_id,
            'student_id', OLD.student_id,
            'gpa_score', OLD.gpa_score,
            'qualify_status', OLD.qualify_status,
            'review_remark', OLD.review_remark
        );
        SET v_new_json = JSON_OBJECT(
            'candidate_id', NEW.candidate_id,
            'poll_id', NEW.poll_id,
            'student_id', NEW.student_id,
            'gpa_score', NEW.gpa_score,
            'qualify_status', NEW.qualify_status,
            'review_remark', NEW.review_remark
        );

        SET v_entry_hash = SHA2(
            CONCAT(
                v_prev_hash, '|',
                'award_candidate', '|',
                CAST(NEW.candidate_id AS CHAR), '|',
                'UPDATE', '|',
                CAST(v_new_json AS CHAR)
            ),
            256
        );

        INSERT INTO sys_audit_change_log (
            table_name, record_pk, operation_type, actor_desc,
            changed_fields, old_row_json, new_row_json,
            prev_hash, entry_hash, created_at
        ) VALUES (
            'award_candidate',
            CAST(NEW.candidate_id AS CHAR),
            'UPDATE',
            v_actor,
            v_changed,
            v_old_json,
            v_new_json,
            v_prev_hash,
            v_entry_hash,
            NOW()
        );
    END IF;
END$$

DELIMITER ;

-- ============================================================================
-- 三、幂等灌入 10 条 IEEE202401 班 2026-09 ~ 2026-12 历史 CDC 审计哈希链种子记录
--     （采用派生表原生 JSON 表达，避免用户变量文本化导致 DECIMAL 精度漂移，
--       每条记录通过 WHERE NOT EXISTS 保证重复执行 100% 幂等且哈希链严格闭合）
-- ============================================================================

-- 种子 1：2026-09-15 预算 #1（名企深度参访专项预算 800.00 元）获批立项（创世节点 prev_hash = 64个0）
INSERT INTO sys_audit_change_log (
    table_name, record_pk, operation_type, actor_desc,
    changed_fields, old_row_json, new_row_json,
    prev_hash, entry_hash, created_at
)
SELECT
    'fund_budget', '1', 'UPDATE', '周怀瑾（班主任 / 教授）',
    JSON_ARRAY('approval_status', 'approver_id', 'approval_comment', 'approved_at'),
    src.old_j,
    src.new_j,
    src.prev_h,
    SHA2(CONCAT(src.prev_h, '|', 'fund_budget', '|', '1', '|', 'UPDATE', '|', CAST(src.new_j AS CHAR)), 256),
    '2026-09-15 16:00:00'
FROM (
    SELECT
        COALESCE((SELECT entry_hash FROM sys_audit_change_log ORDER BY audit_id DESC LIMIT 1), REPEAT('0', 64)) AS prev_h,
        JSON_OBJECT(
            'budget_id', 1,
            'budget_title', '大三秋名企深度参访与学术交流专项预算',
            'planned_amount', 800.00,
            'used_amount', 0.00,
            'approval_status', 'PENDING',
            'approver_id', NULL,
            'approval_comment', NULL
        ) AS old_j,
        JSON_OBJECT(
            'budget_id', 1,
            'budget_title', '大三秋名企深度参访与学术交流专项预算',
            'planned_amount', 800.00,
            'used_amount', 0.00,
            'approval_status', 'APPROVED',
            'approver_id', 1,
            'approval_comment', '名企工程实践契合IEEE荣誉班培养定位，预算测算合理，同意立项。'
        ) AS new_j
) src
WHERE NOT EXISTS (
    SELECT 1 FROM sys_audit_change_log
     WHERE table_name = 'fund_budget' AND record_pk = '1' AND created_at = '2026-09-15 16:00:00'
);

-- 种子 2：2026-09-16 预算 #2（学风建设与班级图书角共建预算 600.00 元）获批立项
INSERT INTO sys_audit_change_log (
    table_name, record_pk, operation_type, actor_desc,
    changed_fields, old_row_json, new_row_json,
    prev_hash, entry_hash, created_at
)
SELECT
    'fund_budget', '2', 'UPDATE', '周怀瑾（班主任 / 教授）',
    JSON_ARRAY('approval_status', 'approver_id', 'approval_comment', 'approved_at'),
    src.old_j,
    src.new_j,
    src.prev_h,
    SHA2(CONCAT(src.prev_h, '|', 'fund_budget', '|', '2', '|', 'UPDATE', '|', CAST(src.new_j AS CHAR)), 256),
    '2026-09-16 10:20:00'
FROM (
    SELECT
        COALESCE((SELECT entry_hash FROM sys_audit_change_log ORDER BY audit_id DESC LIMIT 1), REPEAT('0', 64)) AS prev_h,
        JSON_OBJECT(
            'budget_id', 2,
            'budget_title', '学风建设、期中串讲与班级图书角共建预算',
            'planned_amount', 600.00,
            'used_amount', 0.00,
            'approval_status', 'PENDING',
            'approver_id', NULL,
            'approval_comment', NULL
        ) AS old_j,
        JSON_OBJECT(
            'budget_id', 2,
            'budget_title', '学风建设、期中串讲与班级图书角共建预算',
            'planned_amount', 600.00,
            'used_amount', 0.00,
            'approval_status', 'APPROVED',
            'approver_id', 1,
            'approval_comment', '支持朋辈学业帮扶与班级专业图书角长期建设，请严格凭正规出版物与文印发票核销。'
        ) AS new_j
) src
WHERE NOT EXISTS (
    SELECT 1 FROM sys_audit_change_log
     WHERE table_name = 'fund_budget' AND record_pk = '2' AND created_at = '2026-09-16 10:20:00'
);

-- 种子 3：2026-10-12 预算 #3（十一月示范主题团日与光谷科创研学预算 700.00 元）获批立项
INSERT INTO sys_audit_change_log (
    table_name, record_pk, operation_type, actor_desc,
    changed_fields, old_row_json, new_row_json,
    prev_hash, entry_hash, created_at
)
SELECT
    'fund_budget', '3', 'UPDATE', '周怀瑾（班主任 / 教授）',
    JSON_ARRAY('approval_status', 'approver_id', 'approval_comment', 'approved_at'),
    src.old_j,
    src.new_j,
    src.prev_h,
    SHA2(CONCAT(src.prev_h, '|', 'fund_budget', '|', '3', '|', 'UPDATE', '|', CAST(src.new_j AS CHAR)), 256),
    '2026-10-12 15:10:00'
FROM (
    SELECT
        COALESCE((SELECT entry_hash FROM sys_audit_change_log ORDER BY audit_id DESC LIMIT 1), REPEAT('0', 64)) AS prev_h,
        JSON_OBJECT(
            'budget_id', 3,
            'budget_title', '十一月示范主题团日与光谷科创研学预算',
            'planned_amount', 700.00,
            'used_amount', 0.00,
            'approval_status', 'PENDING',
            'approver_id', NULL,
            'approval_comment', NULL
        ) AS old_j,
        JSON_OBJECT(
            'budget_id', 3,
            'budget_title', '十一月示范主题团日与光谷科创研学预算',
            'planned_amount', 700.00,
            'used_amount', 0.00,
            'approval_status', 'APPROVED',
            'approver_id', 1,
            'approval_comment', '主题鲜明，注意集体出行乘车安全，严禁用于个人餐饮娱乐开支。'
        ) AS new_j
) src
WHERE NOT EXISTS (
    SELECT 1 FROM sys_audit_change_log
     WHERE table_name = 'fund_budget' AND record_pk = '3' AND created_at = '2026-10-12 15:10:00'
);

-- 种子 4：2026-10-16 报销单 #1（CLM2026101501 名企参访大巴定金与铭牌 450.00 元）核销通过
INSERT INTO sys_audit_change_log (
    table_name, record_pk, operation_type, actor_desc,
    changed_fields, old_row_json, new_row_json,
    prev_hash, entry_hash, created_at
)
SELECT
    'expense_claim', '1', 'UPDATE', '周怀瑾（财务终审教师）',
    JSON_ARRAY('audit_status', 'auditor_teacher_id', 'audit_opinion', 'audited_at'),
    src.old_j,
    src.new_j,
    src.prev_h,
    SHA2(CONCAT(src.prev_h, '|', 'expense_claim', '|', '1', '|', 'UPDATE', '|', CAST(src.new_j AS CHAR)), 256),
    '2026-10-16 14:30:00'
FROM (
    SELECT
        COALESCE((SELECT entry_hash FROM sys_audit_change_log ORDER BY audit_id DESC LIMIT 1), REPEAT('0', 64)) AS prev_h,
        JSON_OBJECT(
            'claim_id', 1,
            'claim_no', 'CLM2026101501',
            'budget_id', 1,
            'claim_amount', 450.00,
            'audit_status', 'PENDING',
            'auditor_teacher_id', NULL,
            'audit_opinion', NULL
        ) AS old_j,
        JSON_OBJECT(
            'claim_id', 1,
            'claim_no', 'CLM2026101501',
            'budget_id', 1,
            'claim_amount', 450.00,
            'audit_status', 'APPROVED',
            'auditor_teacher_id', 1,
            'audit_opinion', '票据正规，校企参访交通与铭牌开支属实，准予核销。'
        ) AS new_j
) src
WHERE NOT EXISTS (
    SELECT 1 FROM sys_audit_change_log
     WHERE table_name = 'expense_claim' AND record_pk = '1' AND created_at = '2026-10-16 14:30:00'
);

-- 种子 5：2026-10-28 预算 #4（冬日师生体育联谊与ACM备赛后勤保障预算 800.00 元）获批立项
INSERT INTO sys_audit_change_log (
    table_name, record_pk, operation_type, actor_desc,
    changed_fields, old_row_json, new_row_json,
    prev_hash, entry_hash, created_at
)
SELECT
    'fund_budget', '4', 'UPDATE', '周怀瑾（班主任 / 教授）',
    JSON_ARRAY('approval_status', 'approver_id', 'approval_comment', 'approved_at'),
    src.old_j,
    src.new_j,
    src.prev_h,
    SHA2(CONCAT(src.prev_h, '|', 'fund_budget', '|', '4', '|', 'UPDATE', '|', CAST(src.new_j AS CHAR)), 256),
    '2026-10-28 11:00:00'
FROM (
    SELECT
        COALESCE((SELECT entry_hash FROM sys_audit_change_log ORDER BY audit_id DESC LIMIT 1), REPEAT('0', 64)) AS prev_h,
        JSON_OBJECT(
            'budget_id', 4,
            'budget_title', '冬日师生体育联谊与ACM备赛后勤保障预算',
            'planned_amount', 800.00,
            'used_amount', 0.00,
            'approval_status', 'PENDING',
            'approver_id', NULL,
            'approval_comment', NULL
        ) AS old_j,
        JSON_OBJECT(
            'budget_id', 4,
            'budget_title', '冬日师生体育联谊与ACM备赛后勤保障预算',
            'planned_amount', 800.00,
            'used_amount', 0.00,
            'approval_status', 'APPROVED',
            'approver_id', 1,
            'approval_comment', '劳逸结合，鼓励师生走下网络走向球场，批准执行。'
        ) AS new_j
) src
WHERE NOT EXISTS (
    SELECT 1 FROM sys_audit_change_log
     WHERE table_name = 'fund_budget' AND record_pk = '4' AND created_at = '2026-10-28 11:00:00'
);

-- 种子 6：2026-11-09 报销单 #3（CLM2026110801 示范主题团日光谷科创展交通与物资 520.00 元）核销通过
INSERT INTO sys_audit_change_log (
    table_name, record_pk, operation_type, actor_desc,
    changed_fields, old_row_json, new_row_json,
    prev_hash, entry_hash, created_at
)
SELECT
    'expense_claim', '3', 'UPDATE', '周怀瑾（财务终审教师）',
    JSON_ARRAY('audit_status', 'auditor_teacher_id', 'audit_opinion', 'audited_at'),
    src.old_j,
    src.new_j,
    src.prev_h,
    SHA2(CONCAT(src.prev_h, '|', 'expense_claim', '|', '3', '|', 'UPDATE', '|', CAST(src.new_j AS CHAR)), 256),
    '2026-11-09 16:20:00'
FROM (
    SELECT
        COALESCE((SELECT entry_hash FROM sys_audit_change_log ORDER BY audit_id DESC LIMIT 1), REPEAT('0', 64)) AS prev_h,
        JSON_OBJECT(
            'claim_id', 3,
            'claim_no', 'CLM2026110801',
            'budget_id', 3,
            'claim_amount', 520.00,
            'audit_status', 'PENDING',
            'auditor_teacher_id', NULL,
            'audit_opinion', NULL
        ) AS old_j,
        JSON_OBJECT(
            'claim_id', 3,
            'claim_no', 'CLM2026110801',
            'budget_id', 3,
            'claim_amount', 520.00,
            'audit_status', 'APPROVED',
            'auditor_teacher_id', 1,
            'audit_opinion', '示范主题团日集体研学交通与团务物资相符，同意核销。'
        ) AS new_j
) src
WHERE NOT EXISTS (
    SELECT 1 FROM sys_audit_change_log
     WHERE table_name = 'expense_claim' AND record_pk = '3' AND created_at = '2026-11-09 16:20:00'
);

-- 种子 7：2026-11-18 报销单 #4（CLM2026111701 班级图书角首批原版经典教材采购 300.00 元）核销通过
INSERT INTO sys_audit_change_log (
    table_name, record_pk, operation_type, actor_desc,
    changed_fields, old_row_json, new_row_json,
    prev_hash, entry_hash, created_at
)
SELECT
    'expense_claim', '4', 'UPDATE', '周怀瑾（财务终审教师）',
    JSON_ARRAY('audit_status', 'auditor_teacher_id', 'audit_opinion', 'audited_at'),
    src.old_j,
    src.new_j,
    src.prev_h,
    SHA2(CONCAT(src.prev_h, '|', 'expense_claim', '|', '4', '|', 'UPDATE', '|', CAST(src.new_j AS CHAR)), 256),
    '2026-11-18 09:45:00'
FROM (
    SELECT
        COALESCE((SELECT entry_hash FROM sys_audit_change_log ORDER BY audit_id DESC LIMIT 1), REPEAT('0', 64)) AS prev_h,
        JSON_OBJECT(
            'claim_id', 4,
            'claim_no', 'CLM2026111701',
            'budget_id', 2,
            'claim_amount', 300.00,
            'audit_status', 'PENDING',
            'auditor_teacher_id', NULL,
            'audit_opinion', NULL
        ) AS old_j,
        JSON_OBJECT(
            'claim_id', 4,
            'claim_no', 'CLM2026111701',
            'budget_id', 2,
            'claim_amount', 300.00,
            'audit_status', 'APPROVED',
            'auditor_teacher_id', 1,
            'audit_opinion', '图书已登记入班级图书角资产台账，京东全电发票有效，同意核销。'
        ) AS new_j
) src
WHERE NOT EXISTS (
    SELECT 1 FROM sys_audit_change_log
     WHERE table_name = 'expense_claim' AND record_pk = '4' AND created_at = '2026-11-18 09:45:00'
);

-- 种子 8：2026-11-29 评优候选人 #8（顾言澈 · 优秀学生干部民主评议）资格审查通过
INSERT INTO sys_audit_change_log (
    table_name, record_pk, operation_type, actor_desc,
    changed_fields, old_row_json, new_row_json,
    prev_hash, entry_hash, created_at
)
SELECT
    'award_candidate', '8', 'UPDATE', '许清如（评优监督教师）',
    JSON_ARRAY('qualify_status', 'review_remark'),
    src.old_j,
    src.new_j,
    src.prev_h,
    SHA2(CONCAT(src.prev_h, '|', 'award_candidate', '|', '8', '|', 'UPDATE', '|', CAST(src.new_j AS CHAR)), 256),
    '2026-11-29 16:05:00'
FROM (
    SELECT
        COALESCE((SELECT entry_hash FROM sys_audit_change_log ORDER BY audit_id DESC LIMIT 1), REPEAT('0', 64)) AS prev_h,
        JSON_OBJECT(
            'candidate_id', 8,
            'poll_id', 2,
            'student_id', 4,
            'gpa_score', 3.96,
            'qualify_status', 'PENDING',
            'review_remark', NULL
        ) AS old_j,
        JSON_OBJECT(
            'candidate_id', 8,
            'poll_id', 2,
            'student_id', 4,
            'gpa_score', 3.96,
            'qualify_status', 'QUALIFIED',
            'review_remark', '许清如老师审定：学风引领作用极其显著，深受同学好评，资格通过。'
        ) AS new_j
) src
WHERE NOT EXISTS (
    SELECT 1 FROM sys_audit_change_log
     WHERE table_name = 'award_candidate' AND record_pk = '8' AND created_at = '2026-11-29 16:05:00'
);

-- 种子 9：2026-12-03 报销单 #6（CLM2026120201 冬日师生羽毛球联谊赛用球及场地费 280.00 元）核销通过
INSERT INTO sys_audit_change_log (
    table_name, record_pk, operation_type, actor_desc,
    changed_fields, old_row_json, new_row_json,
    prev_hash, entry_hash, created_at
)
SELECT
    'expense_claim', '6', 'UPDATE', '周怀瑾（财务终审教师）',
    JSON_ARRAY('audit_status', 'auditor_teacher_id', 'audit_opinion', 'audited_at'),
    src.old_j,
    src.new_j,
    src.prev_h,
    SHA2(CONCAT(src.prev_h, '|', 'expense_claim', '|', '6', '|', 'UPDATE', '|', CAST(src.new_j AS CHAR)), 256),
    '2026-12-03 10:30:00'
FROM (
    SELECT
        COALESCE((SELECT entry_hash FROM sys_audit_change_log ORDER BY audit_id DESC LIMIT 1), REPEAT('0', 64)) AS prev_h,
        JSON_OBJECT(
            'claim_id', 6,
            'claim_no', 'CLM2026120201',
            'budget_id', 4,
            'claim_amount', 280.00,
            'audit_status', 'PENDING',
            'auditor_teacher_id', NULL,
            'audit_opinion', NULL
        ) AS old_j,
        JSON_OBJECT(
            'claim_id', 6,
            'claim_no', 'CLM2026120201',
            'budget_id', 4,
            'claim_amount', 280.00,
            'audit_status', 'APPROVED',
            'auditor_teacher_id', 1,
            'audit_opinion', '师生羽毛球联谊赛场地凭证与用球发票齐全，准予核销。'
        ) AS new_j
) src
WHERE NOT EXISTS (
    SELECT 1 FROM sys_audit_change_log
     WHERE table_name = 'expense_claim' AND record_pk = '6' AND created_at = '2026-12-03 10:30:00'
);

-- 种子 10：2026-12-05 请假单 #4（LV2026120501 周子墨 ICPC 东亚总决赛竞赛公假免签）获批
INSERT INTO sys_audit_change_log (
    table_name, record_pk, operation_type, actor_desc,
    changed_fields, old_row_json, new_row_json,
    prev_hash, entry_hash, created_at
)
SELECT
    'leave_request', '4', 'UPDATE', '周怀瑾（请假审批教师）',
    JSON_ARRAY('approval_status', 'reviewer_teacher_id', 'review_comment', 'reviewed_at'),
    src.old_j,
    src.new_j,
    src.prev_h,
    SHA2(CONCAT(src.prev_h, '|', 'leave_request', '|', '4', '|', 'UPDATE', '|', CAST(src.new_j AS CHAR)), 256),
    '2026-12-05 17:40:00'
FROM (
    SELECT
        COALESCE((SELECT entry_hash FROM sys_audit_change_log ORDER BY audit_id DESC LIMIT 1), REPEAT('0', 64)) AS prev_h,
        JSON_OBJECT(
            'leave_id', 4,
            'leave_no', 'LV2026120501',
            'student_id', 8,
            'leave_type', 'COMPETITION',
            'approval_status', 'PENDING',
            'reviewer_teacher_id', NULL,
            'review_comment', NULL
        ) AS old_j,
        JSON_OBJECT(
            'leave_id', 4,
            'leave_no', 'LV2026120501',
            'student_id', 8,
            'leave_type', 'COMPETITION',
            'approval_status', 'APPROVED',
            'reviewer_teacher_id', 1,
            'review_comment', '批准公假！羽毛球联谊赛考勤系统将自动联动本公假单予以免签，全力冲刺总决赛！'
        ) AS new_j
) src
WHERE NOT EXISTS (
    SELECT 1 FROM sys_audit_change_log
     WHERE table_name = 'leave_request' AND record_pk = '4' AND created_at = '2026-12-05 17:40:00'
);

-- ============================================================================
-- 四、RBAC 角色只读审计权限同步（幂等授权）
-- ============================================================================
GRANT SELECT ON class_affairs_db.sys_audit_change_log TO 'role_teacher', 'role_committee';
FLUSH PRIVILEGES;
