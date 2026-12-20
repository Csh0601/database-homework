-- ============================================================================
-- Day 1E Three-Grade Real SZU IEEE Honor Class Roster & BDSC Mentor Migration (DOWN)
-- 文件位置：database/migrations/day01e_ieee_three_grades_real_roster_down.sql
-- 回退说明：安全清理 2025级/2026级扩展数据、2024级新增33..60学籍、第4..58导师及 student 导师扩展列
-- ============================================================================

SET NAMES utf8mb4;
USE class_affairs_db;

DELETE FROM award_poll WHERE poll_id >= 3;
DELETE FROM leave_request WHERE leave_id >= 9;
DELETE FROM class_announcement WHERE announcement_id >= 6;
DELETE FROM notice_read WHERE student_id >= 33;
DELETE FROM notice WHERE notice_id >= 7;
DELETE FROM activity WHERE activity_id >= 9;
DELETE FROM expense_claim WHERE claim_id >= 10;
DELETE FROM fee_collection_batch WHERE batch_id >= 2;
DELETE FROM fund_budget WHERE budget_id >= 6;

-- 临时移除流水表防删触发器以回退 account_id IN (2, 3) 的演示流水，随后立即原样恢复触发器
DROP TRIGGER IF EXISTS trg_before_fund_trans_delete;
DELETE FROM fund_transaction WHERE account_id IN (2, 3);
DELIMITER $$
CREATE TRIGGER trg_before_fund_trans_delete
BEFORE DELETE ON fund_transaction
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = '【审计风控拦截】阳光班费资金流水账为只追加（Append-Only）不可篡改审计记录，严禁删除任何历史流水！';
END$$
DELIMITER ;

DELETE FROM class_fund_account WHERE account_id IN (2, 3);
DELETE FROM committee_member WHERE committee_id >= 7;

-- 移除 student 导师外键与扩展列
ALTER TABLE student DROP FOREIGN KEY fk_student_mentor;
ALTER TABLE student DROP COLUMN mentor_remark, DROP COLUMN mentor_teacher_id;

DELETE FROM student WHERE student_id >= 33;
DELETE FROM teacher WHERE teacher_id >= 4;
DELETE FROM class_info WHERE class_id IN (2, 3);
UPDATE class_info SET student_count = 32 WHERE class_id = 1;
