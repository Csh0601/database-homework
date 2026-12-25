-- 班级事务与活动管理平台视图、触发器、存储例程、事件与 RBAC 授权 (MySQL 8.0)

SET NAMES utf8mb4;
USE class_affairs_db;

-- 视图定义（5 个显式列名视图）

CREATE OR REPLACE VIEW v_activity_overview (
    activity_id,
    class_id,
    class_code,
    class_name,
    title,
    subtitle,
    cover_tag,
    description,
    category_id,
    category_name,
    category_code,
    badge_color,
    publisher_committee_id,
    publisher_student_id,
    publisher_name,
    publisher_position,
    budget_id,
    budget_title,
    budget_planned_amount,
    location,
    start_time,
    end_time,
    reg_deadline,
    max_participants,
    current_participants,
    remaining_slots,
    waitlist_count,
    fill_rate_pct,
    reward_points,
    is_mandatory,
    activity_status,
    has_summary,
    satisfaction_score,
    created_at
) AS
SELECT
    a.activity_id,
    a.class_id,
    ci.class_code,
    ci.class_name,
    a.title,
    a.subtitle,
    a.cover_tag,
    a.description,
    a.category_id,
    ac.category_name,
    ac.category_code,
    ac.badge_color,
    a.publisher_id,
    cm.student_id,
    stu.real_name,
    cm.position_name,
    a.budget_id,
    fb.budget_title,
    fb.planned_amount AS budget_planned_amount,
    a.location,
    a.start_time,
    a.end_time,
    a.reg_deadline,
    a.max_participants,
    a.current_participants,
    GREATEST(a.remaining_slots, 0) AS remaining_slots,
    COALESCE(wl_stat.waitlist_count, 0) AS waitlist_count,
    ROUND(a.current_participants * 100.0 / a.max_participants, 2) AS fill_rate_pct,
    a.reward_points,
    a.is_mandatory,
    a.activity_status,
    IF(asum.summary_id IS NOT NULL, 1, 0) AS has_summary,
    asum.satisfaction_score,
    a.created_at
FROM activity a
JOIN class_info ci ON ci.class_id = a.class_id
JOIN activity_category ac ON ac.category_id = a.category_id
JOIN committee_member cm ON cm.committee_id = a.publisher_id
JOIN student stu ON stu.student_id = cm.student_id
LEFT JOIN fund_budget fb ON fb.budget_id = a.budget_id
LEFT JOIN activity_summary asum ON asum.activity_id = a.activity_id
LEFT JOIN (
    SELECT
        aw.activity_id,
        COUNT(*) AS waitlist_count
    FROM activity_waitlist aw
    WHERE aw.waitlist_status = 'WAITING'
    GROUP BY aw.activity_id
) wl_stat ON wl_stat.activity_id = a.activity_id;

CREATE OR REPLACE VIEW v_class_fund_transparency (
    budget_id,
    account_id,
    account_name,
    class_id,
    term_name,
    budget_title,
    budget_category,
    budget_desc,
    planned_amount,
    used_amount,
    remaining_budget,
    execution_rate_pct,
    approval_status,
    approval_comment,
    approved_at,
    applicant_committee_id,
    applicant_name,
    applicant_position,
    approver_teacher_id,
    approver_teacher_name,
    approver_title,
    approved_claim_count,
    pending_claim_count,
    account_current_balance,
    account_total_income,
    account_total_expense,
    warning_threshold,
    created_at
) AS
SELECT
    fb.budget_id,
    fb.account_id,
    cfa.account_name,
    cfa.class_id,
    fb.term_name,
    fb.budget_title,
    fb.budget_category,
    fb.budget_desc,
    fb.planned_amount,
    fb.used_amount,
    (fb.planned_amount - fb.used_amount) AS remaining_budget,
    ROUND(fb.used_amount * 100.0 / fb.planned_amount, 2) AS execution_rate_pct,
    fb.approval_status,
    fb.approval_comment,
    fb.approved_at,
    fb.applicant_id,
    stu.real_name,
    cm.position_name,
    fb.approver_id,
    t.real_name,
    t.title_name,
    COALESCE(ec_stat.approved_claim_count, 0),
    COALESCE(ec_stat.pending_claim_count, 0),
    cfa.current_balance,
    cfa.total_income,
    cfa.total_expense,
    cfa.warning_threshold,
    fb.created_at
FROM fund_budget fb
JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
JOIN committee_member cm ON cm.committee_id = fb.applicant_id
JOIN student stu ON stu.student_id = cm.student_id
LEFT JOIN teacher t ON t.teacher_id = fb.approver_id
LEFT JOIN (
    SELECT
        ec.budget_id,
        COUNT(CASE WHEN ec.audit_status = 'APPROVED' THEN 1 END) AS approved_claim_count,
        COUNT(CASE WHEN ec.audit_status = 'PENDING'  THEN 1 END) AS pending_claim_count
    FROM expense_claim ec
    GROUP BY ec.budget_id
) ec_stat ON ec_stat.budget_id = fb.budget_id;

CREATE OR REPLACE VIEW v_notice_unread_tracker (
    notice_id,
    class_id,
    title,
    notice_level,
    category_tag,
    published_at,
    confirm_deadline,
    is_overdue,
    publisher_display_name,
    student_id,
    student_no,
    real_name,
    gender,
    dorm_room,
    phone,
    email
) AS
SELECT /*+ JOIN_ORDER(n, s, nr, t, cm, cstu) */
    n.notice_id,
    n.class_id,
    n.title,
    n.notice_level,
    n.category_tag,
    n.published_at,
    n.confirm_deadline,
    IF(n.confirm_deadline IS NOT NULL AND NOW() > n.confirm_deadline, 1, 0) AS is_overdue,
    COALESCE(
        CONCAT(t.real_name, '（', t.title_name, '）'),
        CONCAT(cstu.real_name, '（', cm.position_name, '）')
    ) AS publisher_display_name,
    s.student_id,
    s.student_no,
    s.real_name,
    s.gender,
    s.dorm_room,
    s.phone,
    s.email
FROM notice n
JOIN student s
    ON s.class_id = n.class_id
   AND s.account_status = 'ACTIVE'
LEFT JOIN notice_read nr
    ON nr.notice_id = n.notice_id
   AND nr.student_id = s.student_id
LEFT JOIN teacher t ON t.teacher_id = n.publisher_teacher_id
LEFT JOIN committee_member cm ON cm.committee_id = n.publisher_committee_id
LEFT JOIN student cstu ON cstu.student_id = cm.student_id
WHERE n.require_confirm = 1
  AND nr.student_id IS NULL;

-- 保留 ac.poll_id 投影与 PARTITION BY 一致性以触发 Derived Condition Pushdown，并通过命名窗口消除双次窗口物化
CREATE OR REPLACE VIEW v_award_poll_leaderboard (
    poll_id,
    poll_title,
    term_name,
    poll_category,
    poll_status,
    award_quota,
    max_votes_per_student,
    start_time,
    end_time,
    candidate_id,
    student_id,
    student_no,
    real_name,
    political_status,
    activity_points,
    milestone_count,
    honor_tags,
    achievement_statement,
    qualify_status,
    review_remark,
    vote_count,
    vote_rank,
    is_within_quota
) AS
SELECT
    ac.poll_id,
    ap.poll_title,
    ap.term_name,
    ap.poll_category,
    ap.poll_status,
    ap.award_quota,
    ap.max_votes_per_student,
    ap.start_time,
    ap.end_time,
    ac.candidate_id,
    ac.student_id,
    s.student_no,
    s.real_name,
    s.political_status,
    s.activity_points,
    ac.milestone_count,
    ac.honor_tags,
    ac.achievement_statement,
    ac.qualify_status,
    ac.review_remark,
    ac.vote_count,
    RANK() OVER w_poll AS vote_rank,
    IF(ac.qualify_status = 'QUALIFIED' AND RANK() OVER w_poll <= ap.award_quota, 1, 0) AS is_within_quota
FROM award_candidate ac
JOIN award_poll ap ON ap.poll_id = ac.poll_id
JOIN student s ON s.student_id = ac.student_id
WINDOW w_poll AS (
    PARTITION BY ac.poll_id
    ORDER BY ac.vote_count DESC, s.activity_points DESC, ac.milestone_count DESC
);

-- 采用 MySQL 8.0 LEFT JOIN LATERAL 索引探测与 JOIN_ORDER/NO_BNL 提示，消除小维表 hash join 与全表物化
CREATE OR REPLACE VIEW v_mentor_mentee_overview (
    student_id,
    student_no,
    student_name,
    gender,
    dorm_room,
    class_id,
    class_code,
    class_name,
    grade_year,
    mentor_teacher_id,
    mentor_teacher_no,
    mentor_name,
    mentor_office,
    mentor_remark,
    activity_points,
    account_status,
    registered_activity_cnt,
    attended_session_cnt,
    pending_leave_cnt,
    unread_required_notice_cnt,
    unpaid_fee_cnt
) AS
SELECT /*+ JOIN_ORDER(s, ci) NO_BNL(ci) */
    s.student_id,
    s.student_no,
    s.real_name AS student_name,
    s.gender,
    s.dorm_room,
    s.class_id,
    ci.class_code,
    ci.class_name,
    ci.grade_year,
    s.mentor_teacher_id,
    t.teacher_no AS mentor_teacher_no,
    t.real_name AS mentor_name,
    t.office_room AS mentor_office,
    s.mentor_remark,
    s.activity_points,
    s.account_status,
    COALESCE(reg_agg.cnt, 0) AS registered_activity_cnt,
    COALESCE(att_agg.cnt, 0) AS attended_session_cnt,
    COALESCE(leave_agg.cnt, 0) AS pending_leave_cnt,
    COALESCE(unread_notice_agg.cnt, 0) AS unread_required_notice_cnt,
    COALESCE(fee_agg.cnt, 0) AS unpaid_fee_cnt
FROM student s
JOIN class_info ci ON ci.class_id = s.class_id
LEFT JOIN teacher t ON t.teacher_id = s.mentor_teacher_id
LEFT JOIN LATERAL (
    SELECT COUNT(*) AS cnt
    FROM activity_registration ar
    WHERE ar.student_id = s.student_id
      AND ar.reg_status = 'REGISTERED'
) reg_agg ON TRUE
LEFT JOIN LATERAL (
    SELECT COUNT(*) AS cnt
    FROM checkin_record cr
    WHERE cr.student_id = s.student_id
      AND cr.attendance_status IN ('PRESENT', 'LATE', 'LEAVE')
) att_agg ON TRUE
LEFT JOIN LATERAL (
    SELECT COUNT(*) AS cnt
    FROM leave_request lr
    WHERE lr.student_id = s.student_id
      AND lr.approval_status = 'PENDING'
) leave_agg ON TRUE
LEFT JOIN LATERAL (
    SELECT /*+ JOIN_ORDER(n, nr) */ COUNT(*) AS cnt
    FROM notice n
    LEFT JOIN notice_read nr
      ON nr.notice_id = n.notice_id
     AND nr.student_id = s.student_id
    WHERE n.class_id = s.class_id
      AND n.require_confirm = 1
      AND nr.student_id IS NULL
) unread_notice_agg ON TRUE
LEFT JOIN LATERAL (
    SELECT COUNT(*) AS cnt
    FROM fee_payment fp
    WHERE fp.student_id = s.student_id
      AND fp.pay_status = 'UNPAID'
) fee_agg ON TRUE;

-- 触发器定义（23 个）

DROP TRIGGER IF EXISTS trg_before_activity_reg_insert;
DROP TRIGGER IF EXISTS trg_after_activity_reg_insert;
DROP TRIGGER IF EXISTS trg_before_activity_reg_update;
DROP TRIGGER IF EXISTS trg_after_activity_reg_update;
DROP TRIGGER IF EXISTS trg_after_activity_reg_delete;
DROP TRIGGER IF EXISTS trg_before_activity_waitlist_insert;
DROP TRIGGER IF EXISTS trg_before_activity_waitlist_update;
DROP TRIGGER IF EXISTS trg_before_activity_delete;
DROP TRIGGER IF EXISTS trg_before_fund_budget_update;
DROP TRIGGER IF EXISTS trg_before_expense_claim_approve;
DROP TRIGGER IF EXISTS trg_after_expense_claim_approve;
DROP TRIGGER IF EXISTS trg_before_leave_request_update;
DROP TRIGGER IF EXISTS trg_before_mentor_consult_insert;
DROP TRIGGER IF EXISTS trg_before_mentor_consult_update;
DROP TRIGGER IF EXISTS trg_before_award_vote_insert;
DROP TRIGGER IF EXISTS trg_after_award_vote_insert;
DROP TRIGGER IF EXISTS trg_before_fund_trans_update;
DROP TRIGGER IF EXISTS trg_before_fund_trans_delete;
DROP TRIGGER IF EXISTS trg_cdc_after_budget_update;
DROP TRIGGER IF EXISTS trg_cdc_after_claim_update;
DROP TRIGGER IF EXISTS trg_cdc_after_leave_update;
DROP TRIGGER IF EXISTS trg_cdc_after_candidate_update;
DROP TRIGGER IF EXISTS trg_cdc_after_consult_update;

DELIMITER $$

-- 活动报名名额控制与状态联动

CREATE TRIGGER trg_before_activity_reg_insert
BEFORE INSERT ON activity_registration
FOR EACH ROW
BEGIN
    DECLARE v_act_class_id INT;
    DECLARE v_title VARCHAR(120);
    DECLARE v_status VARCHAR(20);
    DECLARE v_deadline DATETIME;
    DECLARE v_max_part INT;
    DECLARE v_curr_part INT;
    DECLARE v_stu_class_id INT;
    DECLARE v_stu_status VARCHAR(20);
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE v_err_msg VARCHAR(255);
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    SET NEW.reg_status = COALESCE(NEW.reg_status, 'REGISTERED');
    SET NEW.registered_at = COALESCE(NEW.registered_at, @sim_biz_time, NOW());

    IF NEW.reg_status = 'REGISTERED' THEN
        -- 行级排他锁锁定活动，防止绕过存储过程并发直插引发超卖 TOCTOU
        SELECT class_id, title, activity_status, reg_deadline, max_participants, current_participants
          INTO v_act_class_id, v_title, v_status, v_deadline, v_max_part, v_curr_part
          FROM activity
         WHERE activity_id = NEW.activity_id
           FOR UPDATE;

        IF v_not_found = 1 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '所报名的班级活动不存在';
        END IF;

        SET v_not_found = 0;
        SELECT class_id, account_status
          INTO v_stu_class_id, v_stu_status
          FROM student
         WHERE student_id = NEW.student_id
           FOR SHARE;

        IF v_not_found = 1 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '报名学生档案不存在';
        END IF;

        IF v_stu_status <> 'ACTIVE' THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '当前学生账号已停用，无法报名班级活动';
        END IF;

        IF v_stu_class_id <> v_act_class_id THEN
            SET v_err_msg = CONCAT('活动《', v_title, '》仅面向本班学生开放，禁止跨班报名');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        IF v_status IN ('ENDED', 'CANCELLED') THEN
            SET v_err_msg = CONCAT('活动《', v_title, '》当前状态为 ', v_status, '，已停止接受报名');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        IF v_curr_part >= v_max_part OR v_status = 'FULL' THEN
            SET v_err_msg = CONCAT('活动《', v_title, '》报名名额已满（', v_curr_part, '/', v_max_part, '），无法继续报名');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        IF NEW.registered_at > v_deadline THEN
            SET v_err_msg = CONCAT('活动《', v_title, '》已于 ', DATE_FORMAT(v_deadline, '%Y-%m-%d %H:%i'), ' 截止报名');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;
    END IF;
END$$

CREATE TRIGGER trg_after_activity_reg_insert
AFTER INSERT ON activity_registration
FOR EACH ROW
BEGIN
    IF NEW.reg_status = 'REGISTERED' THEN
        UPDATE activity
           SET activity_status = IF(current_participants + 1 >= max_participants AND activity_status = 'OPEN', 'FULL', activity_status),
               current_participants = current_participants + 1
         WHERE activity_id = NEW.activity_id;
    END IF;
END$$

CREATE TRIGGER trg_before_activity_reg_update
BEFORE UPDATE ON activity_registration
FOR EACH ROW
BEGIN
    DECLARE v_act_class_id INT;
    DECLARE v_title VARCHAR(120);
    DECLARE v_status VARCHAR(20);
    DECLARE v_deadline DATETIME;
    DECLARE v_max_part INT;
    DECLARE v_curr_part INT;
    DECLARE v_stu_class_id INT;
    DECLARE v_stu_status VARCHAR(20);
    DECLARE v_now DATETIME;
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE v_err_msg VARCHAR(255);
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    SET v_now = COALESCE(@sim_biz_time, NOW());

    IF OLD.reg_status = 'CANCELLED' AND NEW.reg_status = 'REGISTERED' THEN
        SELECT class_id, title, activity_status, reg_deadline, max_participants, current_participants
          INTO v_act_class_id, v_title, v_status, v_deadline, v_max_part, v_curr_part
          FROM activity
         WHERE activity_id = NEW.activity_id
           FOR UPDATE;

        IF v_not_found = 1 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '所报名的班级活动不存在';
        END IF;

        SET v_not_found = 0;
        SELECT class_id, account_status
          INTO v_stu_class_id, v_stu_status
          FROM student
         WHERE student_id = NEW.student_id
           FOR SHARE;

        IF v_not_found = 1 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '报名学生档案不存在';
        END IF;

        IF v_stu_status <> 'ACTIVE' THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '当前学生账号已停用，无法重新报名班级活动';
        END IF;

        IF v_stu_class_id <> v_act_class_id THEN
            SET v_err_msg = CONCAT('活动《', v_title, '》仅面向本班学生开放，禁止跨班重新报名');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        IF v_status IN ('ENDED', 'CANCELLED') THEN
            SET v_err_msg = CONCAT('活动《', v_title, '》已结束或已取消，无法重新报名');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        IF v_curr_part >= v_max_part OR v_status = 'FULL' THEN
            SET v_err_msg = CONCAT('活动《', v_title, '》当前名额已满（', v_curr_part, '/', v_max_part, '），无法重新报名');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        IF COALESCE(NEW.registered_at, v_now) > v_deadline THEN
            SET v_err_msg = CONCAT('活动《', v_title, '》已过报名截止时间，无法重新报名');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        SET NEW.registered_at = COALESCE(NEW.registered_at, v_now);
        SET NEW.cancelled_at = NULL;
    ELSEIF OLD.reg_status = 'REGISTERED' AND NEW.reg_status = 'CANCELLED' THEN
        SELECT title, activity_status
          INTO v_title, v_status
          FROM activity
         WHERE activity_id = NEW.activity_id
           FOR UPDATE;

        IF v_not_found = 1 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '所关联的班级活动不存在';
        END IF;

        IF v_status = 'ENDED' THEN
            SET v_err_msg = CONCAT('活动《', v_title, '》已结束归档，不可事后退报');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        SET NEW.cancelled_at = COALESCE(NEW.cancelled_at, v_now);
    END IF;
END$$

CREATE TRIGGER trg_after_activity_reg_update
AFTER UPDATE ON activity_registration
FOR EACH ROW
BEGIN
    IF OLD.reg_status = 'CANCELLED' AND NEW.reg_status = 'REGISTERED' THEN
        UPDATE activity
           SET activity_status = IF(current_participants + 1 >= max_participants AND activity_status = 'OPEN', 'FULL', activity_status),
               current_participants = current_participants + 1
         WHERE activity_id = NEW.activity_id;
    ELSEIF OLD.reg_status = 'REGISTERED' AND NEW.reg_status = 'CANCELLED' THEN
        UPDATE activity
           SET activity_status = IF(GREATEST(current_participants - 1, 0) < max_participants AND activity_status = 'FULL', 'OPEN', activity_status),
               current_participants = GREATEST(current_participants - 1, 0)
         WHERE activity_id = NEW.activity_id;
    END IF;
END$$

CREATE TRIGGER trg_after_activity_reg_delete
AFTER DELETE ON activity_registration
FOR EACH ROW
BEGIN
    IF OLD.reg_status = 'REGISTERED' THEN
        UPDATE activity
           SET activity_status = IF(GREATEST(current_participants - 1, 0) < max_participants AND activity_status = 'FULL', 'OPEN', activity_status),
               current_participants = GREATEST(current_participants - 1, 0)
         WHERE activity_id = OLD.activity_id;
    END IF;
END$$

-- 活动满员候补队列准入与状态机保护

CREATE TRIGGER trg_before_activity_waitlist_insert
BEFORE INSERT ON activity_waitlist
FOR EACH ROW
BEGIN
    DECLARE v_act_class_id INT;
    DECLARE v_title VARCHAR(120);
    DECLARE v_status VARCHAR(20);
    DECLARE v_deadline DATETIME;
    DECLARE v_max_part INT;
    DECLARE v_curr_part INT;
    DECLARE v_stu_class_id INT;
    DECLARE v_stu_status VARCHAR(20);
    DECLARE v_already_reg INT DEFAULT 0;
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE v_err_msg VARCHAR(255);
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    SET NEW.waitlist_status = COALESCE(NEW.waitlist_status, 'WAITING');
    SET NEW.joined_at = COALESCE(NEW.joined_at, @sim_biz_time, NOW());

    -- 严格锁序：activity FOR UPDATE -> student FOR SHARE
    SELECT class_id, title, activity_status, reg_deadline, max_participants, current_participants
      INTO v_act_class_id, v_title, v_status, v_deadline, v_max_part, v_curr_part
      FROM activity
     WHERE activity_id = NEW.activity_id
       FOR UPDATE;

    IF v_not_found = 1 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '所候补的班级活动不存在';
    END IF;

    SET v_not_found = 0;
    SELECT class_id, account_status
      INTO v_stu_class_id, v_stu_status
      FROM student
     WHERE student_id = NEW.student_id
       FOR SHARE;

    IF v_not_found = 1 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '候补学生档案不存在';
    END IF;

    IF v_stu_class_id <> v_act_class_id THEN
        SET v_err_msg = CONCAT('活动《', v_title, '》仅面向本班学生开放，禁止跨班加入候补');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
    END IF;

    -- 生产运行严格执行全部候补准入拦截；仅在种子导入历史归档时允许 @seed_bypass_waitlist_guard = 1 放行实时状态拦截
    IF COALESCE(@seed_bypass_waitlist_guard, 0) <> 1 THEN
        IF v_stu_status <> 'ACTIVE' THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '当前学生账号已停用，无法加入活动候补队列';
        END IF;

        IF NEW.waitlist_status = 'PROMOTED' AND COALESCE(@allow_waitlist_promote, 0) <> 1 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '禁止直接插入 PROMOTED 状态的候补记录，须通过 sp_promote_waitlist_safe 原子递补';
        END IF;

        IF NEW.waitlist_status = 'WAITING' THEN
            IF v_status <> 'FULL' OR v_curr_part < v_max_part THEN
                SET v_err_msg = CONCAT('活动《', v_title, '》当前非满员开放状态（状态：', v_status, '，名额：', v_curr_part, '/', v_max_part, '），不可加入候补队列');
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
            END IF;

            IF NEW.joined_at > v_deadline THEN
                SET v_err_msg = CONCAT('活动《', v_title, '》已于 ', DATE_FORMAT(v_deadline, '%Y-%m-%d %H:%i'), ' 截止报名，不可再加入候补');
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
            END IF;

            SELECT COUNT(*)
              INTO v_already_reg
              FROM activity_registration
             WHERE activity_id = NEW.activity_id
               AND student_id = NEW.student_id
               AND reg_status = 'REGISTERED';

            IF v_already_reg > 0 THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '您已成功报名该活动，无需重复加入候补队列';
            END IF;
        END IF;
    END IF;
END$$

CREATE TRIGGER trg_before_activity_waitlist_update
BEFORE UPDATE ON activity_waitlist
FOR EACH ROW
BEGIN
    DECLARE v_act_class_id INT;
    DECLARE v_title VARCHAR(120);
    DECLARE v_status VARCHAR(20);
    DECLARE v_deadline DATETIME;
    DECLARE v_max_part INT;
    DECLARE v_curr_part INT;
    DECLARE v_stu_class_id INT;
    DECLARE v_stu_status VARCHAR(20);
    DECLARE v_already_reg INT DEFAULT 0;
    DECLARE v_now DATETIME;
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE v_err_msg VARCHAR(255);
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    SET v_now = COALESCE(@sim_biz_time, NOW());

    IF OLD.activity_id <> NEW.activity_id OR OLD.student_id <> NEW.student_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '候补记录不可篡改关联活动或候补学生归属';
    END IF;

    IF OLD.waitlist_status IN ('PROMOTED', 'EXPIRED') AND NEW.waitlist_status <> OLD.waitlist_status THEN
        SET v_err_msg = CONCAT('该候补记录已处于终态（', OLD.waitlist_status, '），禁止状态回退或篡改');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
    END IF;

    IF NEW.waitlist_status = 'PROMOTED' AND OLD.waitlist_status <> 'PROMOTED' THEN
        IF COALESCE(@allow_waitlist_promote, 0) <> 1 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = '候补转正必须通过 sp_promote_waitlist_safe 原子执行，禁止直接手工置为 PROMOTED';
        END IF;
        IF OLD.waitlist_status <> 'WAITING' THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = '仅处于 WAITING 状态的候补记录允许执行递补转正';
        END IF;
        SET NEW.promoted_at = COALESCE(NEW.promoted_at, v_now);
    ELSEIF NEW.waitlist_status = 'CANCELLED' AND OLD.waitlist_status <> 'CANCELLED' THEN
        IF OLD.waitlist_status <> 'WAITING' THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = '仅处于 WAITING 状态的候补记录允许主动取消';
        END IF;
        SET NEW.cancelled_at = COALESCE(NEW.cancelled_at, v_now);
    ELSEIF OLD.waitlist_status = 'CANCELLED' AND NEW.waitlist_status = 'WAITING' THEN
        -- 允许主动取消后的学生重新排队，须重新执行全套满员候补校验
        SELECT class_id, title, activity_status, reg_deadline, max_participants, current_participants
          INTO v_act_class_id, v_title, v_status, v_deadline, v_max_part, v_curr_part
          FROM activity
         WHERE activity_id = NEW.activity_id
           FOR UPDATE;

        IF v_not_found = 1 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '所候补的班级活动不存在';
        END IF;

        SET v_not_found = 0;
        SELECT class_id, account_status
          INTO v_stu_class_id, v_stu_status
          FROM student
         WHERE student_id = NEW.student_id
           FOR SHARE;

        IF v_not_found = 1 OR v_stu_status <> 'ACTIVE' THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '当前学生档案异常或已停用，无法重新加入候补队列';
        END IF;

        IF v_stu_class_id <> v_act_class_id THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该活动仅面向本班学生开放，禁止跨班加入候补';
        END IF;

        IF v_status <> 'FULL' OR v_curr_part < v_max_part THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '活动当前非满员状态，不可重新加入候补队列';
        END IF;

        IF v_now > v_deadline THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '活动已过报名截止时间，不可重新加入候补队列';
        END IF;

        SELECT COUNT(*)
          INTO v_already_reg
          FROM activity_registration
         WHERE activity_id = NEW.activity_id
           AND student_id = NEW.student_id
           AND reg_status = 'REGISTERED';

        IF v_already_reg > 0 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '您已成功报名该活动，无需重新加入候补队列';
        END IF;

        SET NEW.joined_at = v_now;
        SET NEW.cancelled_at = NULL;
        SET NEW.promoted_at = NULL;
    END IF;
END$$

-- 已结算活动归档防误删保护

CREATE TRIGGER trg_before_activity_delete
BEFORE DELETE ON activity
FOR EACH ROW
BEGIN
    IF EXISTS (
        SELECT 1
          FROM checkin_session
         WHERE activity_id = OLD.activity_id
           AND session_status = 'SETTLED'
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '【考勤归档保护】该活动已完成考勤与素拓积分结算，不可直接删除历史活动！';
    END IF;
END$$

-- 专项预算终审状态不可逆保护（允许已批准预算累加核销 used_amount）

CREATE TRIGGER trg_before_fund_budget_update
BEFORE UPDATE ON fund_budget
FOR EACH ROW
BEGIN
    IF OLD.approval_status IN ('APPROVED', 'REJECTED')
       AND NOT (OLD.approval_status <=> NEW.approval_status) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '该专项预算已完成终审，禁止回退或覆盖预算审批状态';
    END IF;

    IF OLD.approval_status = 'PENDING' AND NEW.approval_status IN ('APPROVED', 'REJECTED') THEN
        SET NEW.approved_at = COALESCE(NEW.approved_at, @sim_biz_time, NOW());
    END IF;
END$$

-- 报销审批三级财务风控与自动核销生流水

CREATE TRIGGER trg_before_expense_claim_approve
BEFORE UPDATE ON expense_claim
FOR EACH ROW
BEGIN
    DECLARE v_account_id INT DEFAULT NULL;
    DECLARE v_budget_title VARCHAR(120);
    DECLARE v_planned DECIMAL(10,2);
    DECLARE v_used DECIMAL(10,2);
    DECLARE v_rem_budget DECIMAL(10,2);
    DECLARE v_bgt_status VARCHAR(20);
    DECLARE v_curr_balance DECIMAL(10,2);
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE v_err_msg VARCHAR(255);
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF OLD.audit_status = 'APPROVED' AND NEW.audit_status <> 'APPROVED' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '该报销单已核销入账并生成资金流水，不可回退审核状态';
    ELSEIF OLD.audit_status <> 'PENDING' AND NEW.audit_status IN ('APPROVED', 'REJECTED') THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '该报销申请已完成终审，不可重复审批或覆盖审定结果';
    END IF;

    IF OLD.audit_status = 'PENDING' AND NEW.audit_status = 'APPROVED' THEN
        -- 严格锁序：先只读定位 account_id，随后先锁 class_fund_account FOR UPDATE，再锁 fund_budget FOR UPDATE
        SELECT account_id
          INTO v_account_id
          FROM fund_budget
         WHERE budget_id = NEW.budget_id;

        IF v_not_found = 1 OR v_account_id IS NULL THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = '关联专项预算不存在，无法核销报销';
        END IF;

        SET v_not_found = 0;
        SELECT current_balance
          INTO v_curr_balance
          FROM class_fund_account
         WHERE account_id = v_account_id
           FOR UPDATE;

        IF v_not_found = 1 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = '关联班费专户不存在，无法核销报销';
        END IF;

        SET v_not_found = 0;
        SELECT budget_title, planned_amount, used_amount, approval_status
          INTO v_budget_title, v_planned, v_used, v_bgt_status
          FROM fund_budget
         WHERE budget_id = NEW.budget_id
           AND account_id = v_account_id
           FOR UPDATE;

        IF v_not_found = 1 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = '关联专项预算与班费专户归属不一致，无法核销报销';
        END IF;

        IF v_bgt_status <> 'APPROVED' THEN
            SET v_err_msg = CONCAT('关联预算《', v_budget_title, '》尚未通过审批（当前状态：', v_bgt_status, '），暂不可核销报销');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        SET v_rem_budget = v_planned - v_used;
        IF v_used + NEW.claim_amount > v_planned THEN
            SET v_err_msg = CONCAT(
                '专项预算《', v_budget_title,
                '》剩余额度为 ', v_rem_budget, ' 元，本次申请报销 ', NEW.claim_amount,
                ' 元（超出 ', (NEW.claim_amount - v_rem_budget), ' 元），无法核销'
            );
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        IF v_curr_balance < NEW.claim_amount THEN
            SET v_err_msg = CONCAT(
                '班费专户当前可用余额为 ', v_curr_balance,
                ' 元，不足以核销本次报销金额 ', NEW.claim_amount, ' 元'
            );
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        SET NEW.audited_at = COALESCE(NEW.audited_at, @sim_biz_time, NOW());
    END IF;
END$$

CREATE TRIGGER trg_after_expense_claim_approve
AFTER UPDATE ON expense_claim
FOR EACH ROW
BEGIN
    DECLARE v_account_id INT;
    DECLARE v_curr_balance DECIMAL(10,2);
    DECLARE v_new_balance DECIMAL(10,2);
    DECLARE v_applicant_name VARCHAR(50);
    DECLARE v_effective_time DATETIME;

    IF OLD.audit_status = 'PENDING' AND NEW.audit_status = 'APPROVED' THEN
        SET v_effective_time = COALESCE(NEW.audited_at, @sim_biz_time, NOW());

        SELECT fb.account_id, cfa.current_balance
          INTO v_account_id, v_curr_balance
          FROM fund_budget fb
          JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
         WHERE fb.budget_id = NEW.budget_id;

        SELECT real_name INTO v_applicant_name
          FROM student
         WHERE student_id = NEW.applicant_id;

        UPDATE fund_budget
           SET used_amount = used_amount + NEW.claim_amount
         WHERE budget_id = NEW.budget_id;

        SET v_new_balance = v_curr_balance - NEW.claim_amount;
        UPDATE class_fund_account
           SET current_balance = current_balance - NEW.claim_amount,
               total_expense = total_expense + NEW.claim_amount,
               updated_at = v_effective_time
         WHERE account_id = v_account_id;

        INSERT INTO fund_transaction (
            account_id, trans_no, trans_type, amount, balance_after,
            ref_type, ref_id, counterparty, summary, trans_time
        ) VALUES (
            v_account_id,
            CONCAT('TRX-EXP-', DATE_FORMAT(v_effective_time, '%Y%m%d'), '-', LPAD(NEW.claim_id, 4, '0')),
            'EXPENSE',
            NEW.claim_amount,
            v_new_balance,
            'EXPENSE_CLAIM',
            NEW.claim_id,
            NEW.vendor_name,
            CONCAT('【报销核销】', NEW.claim_title, '（单号：', NEW.claim_no, '，经办：', v_applicant_name, '）'),
            v_effective_time
        );
    END IF;
END$$

-- 请假审批与返校销假强状态机保护

CREATE TRIGGER trg_before_leave_request_update
BEFORE UPDATE ON leave_request
FOR EACH ROW
BEGIN
    DECLARE v_now DATETIME;
    DECLARE v_err_msg VARCHAR(255);
    SET v_now = COALESCE(@sim_biz_time, NOW());

    IF OLD.student_id <> NEW.student_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '请假申请单禁止篡改申请人归属';
    END IF;

    IF OLD.approval_status <> NEW.approval_status THEN
        IF OLD.approval_status = 'PENDING' AND NEW.approval_status IN ('APPROVED', 'REJECTED') THEN
            SET NEW.reviewed_at = COALESCE(NEW.reviewed_at, v_now);
        ELSEIF OLD.approval_status = 'APPROVED' AND NEW.approval_status = 'REPORTED_BACK' THEN
            SET NEW.report_back_time = COALESCE(NEW.report_back_time, v_now);
            IF NEW.return_channel IS NULL THEN
                SET NEW.return_channel = IF(NEW.return_confirm_by IS NOT NULL, 'TEACHER_CONFIRM', 'STUDENT_SELF');
            END IF;
        ELSE
            SET v_err_msg = CONCAT('请假状态流转非法：不允许从 ', OLD.approval_status, ' 直接变更为 ', NEW.approval_status);
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;
    ELSEIF OLD.approval_status IN ('REJECTED', 'REPORTED_BACK') THEN
        IF NOT (OLD.reviewer_teacher_id <=> NEW.reviewer_teacher_id)
           OR NOT (OLD.review_comment <=> NEW.review_comment)
           OR NOT (OLD.reviewed_at <=> NEW.reviewed_at)
           OR NOT (OLD.report_back_time <=> NEW.report_back_time)
           OR NOT (OLD.return_confirm_by <=> NEW.return_confirm_by)
           OR NOT (OLD.return_channel <=> NEW.return_channel) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '已驳回或已销假归档的请假单禁止篡改核心审批与销假字段';
        END IF;
    END IF;
END$$

-- 本科生导师约谈预约校验、时段冲突拦截与强状态机保护

CREATE TRIGGER trg_before_mentor_consult_insert
BEFORE INSERT ON mentor_consultation
FOR EACH ROW
BEGIN
    DECLARE v_teacher_class_id INT;
    DECLARE v_teacher_role VARCHAR(30);
    DECLARE v_stu_class_id INT;
    DECLARE v_stu_status VARCHAR(20);
    DECLARE v_stu_mentor_id INT;
    DECLARE v_conflict_cnt INT DEFAULT 0;
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    SET NEW.consultation_status = COALESCE(NEW.consultation_status, 'REQUESTED');
    SET NEW.created_at = COALESCE(NEW.created_at, @sim_biz_time, NOW());

    -- 排他锁锁定目标导师记录，串行化同一导师的并发预约插入以防时段冲突 TOCTOU
    SELECT class_id, role_type
      INTO v_teacher_class_id, v_teacher_role
      FROM teacher
     WHERE teacher_id = NEW.mentor_teacher_id
       FOR UPDATE;

    IF v_not_found = 1 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '所预约的导师或指导教师档案不存在';
    END IF;

    SET v_not_found = 0;
    SELECT class_id, account_status, mentor_teacher_id
      INTO v_stu_class_id, v_stu_status, v_stu_mentor_id
      FROM student
     WHERE student_id = NEW.student_id
       FOR SHARE;

    IF v_not_found = 1 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '预约学生档案不存在';
    END IF;

    IF v_stu_status <> 'ACTIVE' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '当前学生账号已停用，无法发起导师约谈预约';
    END IF;

    -- 跨三届严格校验：须为本人绑定学业导师，或本班班主任/辅导员
    IF NOT (
        (v_stu_mentor_id IS NOT NULL AND NEW.mentor_teacher_id = v_stu_mentor_id)
        OR (v_teacher_class_id = v_stu_class_id AND v_teacher_role IN ('HEAD_TEACHER', 'COUNSELOR'))
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '仅允许预约本人绑定的学业导师，或本班班主任/辅导员进行一对一约谈';
    END IF;

    IF NEW.consultation_status IN ('REQUESTED', 'CONFIRMED') THEN
        SELECT COUNT(*)
          INTO v_conflict_cnt
          FROM mentor_consultation
         WHERE mentor_teacher_id = NEW.mentor_teacher_id
           AND consultation_status IN ('REQUESTED', 'CONFIRMED')
           AND scheduled_start < NEW.scheduled_end
           AND scheduled_end > NEW.scheduled_start;

        IF v_conflict_cnt > 0 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = '该导师在所选时段已有待确认或已确认的约谈安排，请改选其他空闲时段';
        END IF;
    END IF;

    IF NEW.consultation_status = 'CONFIRMED' AND NEW.confirmed_at IS NULL THEN
        SET NEW.confirmed_at = COALESCE(@sim_biz_time, NOW());
    END IF;
END$$

CREATE TRIGGER trg_before_mentor_consult_update
BEFORE UPDATE ON mentor_consultation
FOR EACH ROW
BEGIN
    DECLARE v_lock_tid INT DEFAULT NULL;
    DECLARE v_conflict_cnt INT DEFAULT 0;
    DECLARE v_now DATETIME;
    DECLARE v_err_msg VARCHAR(255);

    SET v_now = COALESCE(@sim_biz_time, NOW());

    IF OLD.student_id <> NEW.student_id OR OLD.mentor_teacher_id <> NEW.mentor_teacher_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '导师约谈记录禁止篡改预约学生或对应导师归属';
    END IF;

    IF OLD.consultation_status <> NEW.consultation_status THEN
        IF OLD.consultation_status = 'REQUESTED' AND NEW.consultation_status IN ('CONFIRMED', 'CANCELLED') THEN
            IF NEW.consultation_status = 'CONFIRMED' THEN
                SET NEW.confirmed_at = COALESCE(NEW.confirmed_at, v_now);
            END IF;
        ELSEIF OLD.consultation_status = 'CONFIRMED' AND NEW.consultation_status IN ('COMPLETED', 'CANCELLED', 'NO_SHOW') THEN
            IF NEW.consultation_status = 'COMPLETED' THEN
                IF NEW.mentor_minutes IS NULL OR TRIM(NEW.mentor_minutes) = '' THEN
                    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '完成导师约谈归档前必须填写导师指导纪要（mentor_minutes）';
                END IF;
                SET NEW.completed_at = COALESCE(NEW.completed_at, v_now);
            END IF;
        ELSE
            SET v_err_msg = CONCAT('导师约谈状态流转非法：不允许从 ', OLD.consultation_status, ' 变更为 ', NEW.consultation_status);
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;
    ELSEIF OLD.consultation_status = 'COMPLETED' THEN
        -- 已完成归档的约谈仅允许学生补填评分与复盘反馈，禁止篡改其他归档核心字段
        IF NOT (OLD.consultation_no <=> NEW.consultation_no)
           OR NOT (OLD.topic_category <=> NEW.topic_category)
           OR NOT (OLD.topic_title <=> NEW.topic_title)
           OR NOT (OLD.student_agenda <=> NEW.student_agenda)
           OR NOT (OLD.scheduled_start <=> NEW.scheduled_start)
           OR NOT (OLD.scheduled_end <=> NEW.scheduled_end)
           OR NOT (OLD.meeting_location <=> NEW.meeting_location)
           OR NOT (OLD.mentor_minutes <=> NEW.mentor_minutes)
           OR NOT (OLD.follow_up_action <=> NEW.follow_up_action)
           OR NOT (OLD.confirmed_at <=> NEW.confirmed_at)
           OR NOT (OLD.completed_at <=> NEW.completed_at) THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = '已完成归档的导师约谈仅允许补填学生评分与反馈，禁止篡改历史纪要与排期';
        END IF;
    ELSEIF OLD.consultation_status IN ('CANCELLED', 'NO_SHOW') THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '已取消或已标记爽约的导师约谈记录不可再修改';
    END IF;

    -- 若在有效预约状态下调整了时间段，须重新校验导师排期冲突
    IF NEW.consultation_status IN ('REQUESTED', 'CONFIRMED')
       AND (OLD.scheduled_start <> NEW.scheduled_start OR OLD.scheduled_end <> NEW.scheduled_end) THEN
        SELECT teacher_id INTO v_lock_tid
          FROM teacher
         WHERE teacher_id = NEW.mentor_teacher_id
           FOR UPDATE;

        SELECT COUNT(*)
          INTO v_conflict_cnt
          FROM mentor_consultation
         WHERE mentor_teacher_id = NEW.mentor_teacher_id
           AND consultation_id <> OLD.consultation_id
           AND consultation_status IN ('REQUESTED', 'CONFIRMED')
           AND scheduled_start < NEW.scheduled_end
           AND scheduled_end > NEW.scheduled_start;

        IF v_conflict_cnt > 0 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = '调整后的约谈时段与该导师其他预约冲突，请重新选择时间';
        END IF;
    END IF;
END$$

-- 评优投票资格、禁自投与单人票数上限并发控制

CREATE TRIGGER trg_before_award_vote_insert
BEFORE INSERT ON award_vote
FOR EACH ROW
BEGIN
    DECLARE v_poll_id INT;
    DECLARE v_poll_class_id INT;
    DECLARE v_cand_student_id INT;
    DECLARE v_qualify_status VARCHAR(20);
    DECLARE v_poll_title VARCHAR(120);
    DECLARE v_max_votes INT;
    DECLARE v_start_time DATETIME;
    DECLARE v_end_time DATETIME;
    DECLARE v_poll_status VARCHAR(20);
    DECLARE v_voted_cnt INT DEFAULT 0;
    DECLARE v_lock_student_id INT DEFAULT NULL;
    DECLARE v_voter_class_id INT DEFAULT NULL;
    DECLARE v_voter_status VARCHAR(20) DEFAULT NULL;
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE v_err_msg VARCHAR(255);
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    -- 排他锁锁定投票人记录，串行化同生并发投票以防幻读超投
    SELECT student_id, class_id, account_status
      INTO v_lock_student_id, v_voter_class_id, v_voter_status
      FROM student
     WHERE student_id = NEW.voter_student_id
       FOR UPDATE;

    IF v_not_found = 1 OR v_lock_student_id IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '投票学生档案不存在';
    END IF;

    IF v_voter_status <> 'ACTIVE' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '当前学生账号已停用，无法参与民主评优投票';
    END IF;

    SET v_not_found = 0;
    SET NEW.voted_at = COALESCE(NEW.voted_at, @sim_biz_time, NOW());

    SELECT ac.poll_id, ap.class_id, ac.student_id, ac.qualify_status,
           ap.poll_title, ap.max_votes_per_student, ap.start_time, ap.end_time, ap.poll_status
      INTO v_poll_id, v_poll_class_id, v_cand_student_id, v_qualify_status,
           v_poll_title, v_max_votes, v_start_time, v_end_time, v_poll_status
      FROM award_candidate ac
      JOIN award_poll ap ON ap.poll_id = ac.poll_id
     WHERE ac.candidate_id = NEW.candidate_id;

    IF v_not_found = 1 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '目标评优候选人不存在';
    END IF;

    IF v_voter_class_id <> v_poll_class_id THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '民主评优仅限本班在籍学生参与，禁止跨班投票';
    END IF;

    IF v_cand_student_id = NEW.voter_student_id THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '民主评议严禁候选人本人给自己投票，请选择其他合规候选人';
    END IF;

    IF v_poll_status <> 'VOTING' OR NEW.voted_at < v_start_time OR NEW.voted_at > v_end_time THEN
        SET v_err_msg = CONCAT('评优项目《', v_poll_title, '》当前不在有效投票时段内（状态：', v_poll_status, '）');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
    END IF;

    IF v_qualify_status <> 'QUALIFIED' THEN
        SET v_err_msg = CONCAT('该候选人当前资格状态为 ', v_qualify_status, '，尚未通过资格审查，暂不可投票');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
    END IF;

    SELECT COUNT(*)
      INTO v_voted_cnt
      FROM award_vote av
      JOIN award_candidate ac ON ac.candidate_id = av.candidate_id
     WHERE ac.poll_id = v_poll_id
       AND av.voter_student_id = NEW.voter_student_id;

    IF v_voted_cnt >= v_max_votes THEN
        SET v_err_msg = CONCAT(
            '您在《', v_poll_title,
            '》中已达个人选票上限（', v_voted_cnt, '/', v_max_votes,
            ' 票），不可超额投票'
        );
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
    END IF;
END$$

CREATE TRIGGER trg_after_award_vote_insert
AFTER INSERT ON award_vote
FOR EACH ROW
BEGIN
    UPDATE award_candidate
       SET vote_count = vote_count + 1
     WHERE candidate_id = NEW.candidate_id;
END$$

-- 资金流水只追加（Append-Only）保护

CREATE TRIGGER trg_before_fund_trans_update
BEFORE UPDATE ON fund_transaction
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = '班费资金流水为只追加审计账目，不可修改历史流水';
END$$

CREATE TRIGGER trg_before_fund_trans_delete
BEFORE DELETE ON fund_transaction
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = '班费资金流水为只追加审计账目，不可删除历史流水';
END$$

-- JSON CDC SHA-256 链式审计触发器（链尾 FOR UPDATE 串行化写入，依赖 MySQL 8.0 JSON 规范化键序与 FOLLOWS 顺序）

CREATE TRIGGER trg_cdc_after_budget_update
AFTER UPDATE ON fund_budget
FOR EACH ROW
BEGIN
    DECLARE v_prev_hash CHAR(64) DEFAULT REPEAT('0', 64);
    DECLARE v_actor VARCHAR(100) DEFAULT 'SYSTEM';
    DECLARE v_changed JSON;
    DECLARE v_old_json JSON;
    DECLARE v_new_json JSON;
    DECLARE v_now DATETIME;
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NOT (OLD.approval_status <=> NEW.approval_status) THEN
        SET v_now = COALESCE(@sim_biz_time, NEW.approved_at, NOW());

        SELECT entry_hash INTO v_prev_hash
          FROM sys_audit_change_log
         ORDER BY audit_id DESC
         LIMIT 1
           FOR UPDATE;
        IF v_not_found = 1 THEN
            SET v_prev_hash = REPEAT('0', 64);
        END IF;

        IF NEW.approver_id IS NOT NULL THEN
            SET v_not_found = 0;
            SELECT CONCAT(real_name, '（指导教师）') INTO v_actor
              FROM teacher
             WHERE teacher_id = NEW.approver_id;
            IF v_not_found = 1 THEN
                SET v_actor = CONCAT('教师#', NEW.approver_id);
            END IF;
        END IF;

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
            SHA2(CONCAT_WS('|', v_prev_hash, 'fund_budget', CAST(NEW.budget_id AS CHAR), 'UPDATE', CAST(v_new_json AS CHAR)), 256),
            v_now
        );
    END IF;
END$$

CREATE TRIGGER trg_cdc_after_claim_update
AFTER UPDATE ON expense_claim
FOR EACH ROW FOLLOWS trg_after_expense_claim_approve
BEGIN
    DECLARE v_prev_hash CHAR(64) DEFAULT REPEAT('0', 64);
    DECLARE v_actor VARCHAR(100) DEFAULT 'SYSTEM';
    DECLARE v_changed JSON;
    DECLARE v_old_json JSON;
    DECLARE v_new_json JSON;
    DECLARE v_now DATETIME;
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NOT (OLD.audit_status <=> NEW.audit_status) THEN
        SET v_now = COALESCE(@sim_biz_time, NEW.audited_at, NOW());

        SELECT entry_hash INTO v_prev_hash
          FROM sys_audit_change_log
         ORDER BY audit_id DESC
         LIMIT 1
           FOR UPDATE;
        IF v_not_found = 1 THEN
            SET v_prev_hash = REPEAT('0', 64);
        END IF;

        IF NEW.auditor_teacher_id IS NOT NULL THEN
            SET v_not_found = 0;
            SELECT CONCAT(real_name, '（财务终审教师）') INTO v_actor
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
            SHA2(CONCAT_WS('|', v_prev_hash, 'expense_claim', CAST(NEW.claim_id AS CHAR), 'UPDATE', CAST(v_new_json AS CHAR)), 256),
            v_now
        );
    END IF;
END$$

CREATE TRIGGER trg_cdc_after_leave_update
AFTER UPDATE ON leave_request
FOR EACH ROW
BEGIN
    DECLARE v_prev_hash CHAR(64) DEFAULT REPEAT('0', 64);
    DECLARE v_actor VARCHAR(100) DEFAULT 'SYSTEM';
    DECLARE v_changed JSON;
    DECLARE v_old_json JSON;
    DECLARE v_new_json JSON;
    DECLARE v_now DATETIME;
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NOT (OLD.approval_status <=> NEW.approval_status) THEN
        SET v_now = COALESCE(@sim_biz_time, NEW.report_back_time, NEW.reviewed_at, NOW());

        SELECT entry_hash INTO v_prev_hash
          FROM sys_audit_change_log
         ORDER BY audit_id DESC
         LIMIT 1
           FOR UPDATE;
        IF v_not_found = 1 THEN
            SET v_prev_hash = REPEAT('0', 64);
        END IF;

        IF NEW.approval_status = 'REPORTED_BACK' THEN
            IF NEW.return_channel = 'TEACHER_CONFIRM' AND NEW.return_confirm_by IS NOT NULL THEN
                SET v_not_found = 0;
                SELECT CONCAT(real_name, '（教师核验销假）') INTO v_actor
                  FROM teacher
                 WHERE teacher_id = NEW.return_confirm_by;
                IF v_not_found = 1 THEN
                    SET v_actor = CONCAT('教师#', NEW.return_confirm_by);
                END IF;
            ELSE
                SET v_not_found = 0;
                SELECT CONCAT(real_name, '（学生返校销假）') INTO v_actor
                  FROM student
                 WHERE student_id = NEW.student_id;
                IF v_not_found = 1 THEN
                    SET v_actor = CONCAT('学生#', NEW.student_id);
                END IF;
            END IF;
        ELSEIF NEW.reviewer_teacher_id IS NOT NULL THEN
            SET v_not_found = 0;
            SELECT CONCAT(real_name, '（请假审批教师）') INTO v_actor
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
        IF NOT (OLD.return_confirm_by <=> NEW.return_confirm_by) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'return_confirm_by');
        END IF;
        IF NOT (OLD.return_channel <=> NEW.return_channel) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'return_channel');
        END IF;
        IF NOT (OLD.return_note <=> NEW.return_note) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'return_note');
        END IF;

        SET v_old_json = JSON_OBJECT(
            'leave_id', OLD.leave_id,
            'leave_no', OLD.leave_no,
            'student_id', OLD.student_id,
            'leave_type', OLD.leave_type,
            'approval_status', OLD.approval_status,
            'reviewer_teacher_id', OLD.reviewer_teacher_id,
            'review_comment', OLD.review_comment,
            'return_confirm_by', OLD.return_confirm_by,
            'return_channel', OLD.return_channel,
            'return_note', OLD.return_note
        );
        SET v_new_json = JSON_OBJECT(
            'leave_id', NEW.leave_id,
            'leave_no', NEW.leave_no,
            'student_id', NEW.student_id,
            'leave_type', NEW.leave_type,
            'approval_status', NEW.approval_status,
            'reviewer_teacher_id', NEW.reviewer_teacher_id,
            'review_comment', NEW.review_comment,
            'return_confirm_by', NEW.return_confirm_by,
            'return_channel', NEW.return_channel,
            'return_note', NEW.return_note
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
            SHA2(CONCAT_WS('|', v_prev_hash, 'leave_request', CAST(NEW.leave_id AS CHAR), 'UPDATE', CAST(v_new_json AS CHAR)), 256),
            v_now
        );
    END IF;
END$$

CREATE TRIGGER trg_cdc_after_candidate_update
AFTER UPDATE ON award_candidate
FOR EACH ROW
BEGIN
    DECLARE v_prev_hash CHAR(64) DEFAULT REPEAT('0', 64);
    DECLARE v_actor VARCHAR(100) DEFAULT '评优评议监督组';
    DECLARE v_changed JSON;
    DECLARE v_old_json JSON;
    DECLARE v_new_json JSON;
    DECLARE v_now DATETIME;
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NOT (OLD.qualify_status <=> NEW.qualify_status) THEN
        SET v_now = COALESCE(@sim_biz_time, NOW());

        SELECT entry_hash INTO v_prev_hash
          FROM sys_audit_change_log
         ORDER BY audit_id DESC
         LIMIT 1
           FOR UPDATE;
        IF v_not_found = 1 THEN
            SET v_prev_hash = REPEAT('0', 64);
        END IF;

        SET v_not_found = 0;
        SELECT CONCAT(t.real_name, '（评优监督教师）') INTO v_actor
          FROM award_poll ap
          JOIN teacher t ON t.teacher_id = ap.supervisor_teacher_id
         WHERE ap.poll_id = NEW.poll_id;
        IF v_not_found = 1 THEN
            SET v_actor = '评优评议监督组';
        END IF;

        SET v_changed = JSON_ARRAY('qualify_status');
        IF NOT (OLD.milestone_count <=> NEW.milestone_count) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'milestone_count');
        END IF;
        IF NOT (OLD.review_remark <=> NEW.review_remark) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'review_remark');
        END IF;

        SET v_old_json = JSON_OBJECT(
            'candidate_id', OLD.candidate_id,
            'poll_id', OLD.poll_id,
            'student_id', OLD.student_id,
            'milestone_count', OLD.milestone_count,
            'qualify_status', OLD.qualify_status,
            'review_remark', OLD.review_remark
        );
        SET v_new_json = JSON_OBJECT(
            'candidate_id', NEW.candidate_id,
            'poll_id', NEW.poll_id,
            'student_id', NEW.student_id,
            'milestone_count', NEW.milestone_count,
            'qualify_status', NEW.qualify_status,
            'review_remark', NEW.review_remark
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
            SHA2(CONCAT_WS('|', v_prev_hash, 'award_candidate', CAST(NEW.candidate_id AS CHAR), 'UPDATE', CAST(v_new_json AS CHAR)), 256),
            v_now
        );
    END IF;
END$$

CREATE TRIGGER trg_cdc_after_consult_update
AFTER UPDATE ON mentor_consultation
FOR EACH ROW
BEGIN
    DECLARE v_prev_hash CHAR(64) DEFAULT REPEAT('0', 64);
    DECLARE v_actor VARCHAR(100) DEFAULT 'SYSTEM';
    DECLARE v_changed JSON;
    DECLARE v_old_json JSON;
    DECLARE v_new_json JSON;
    DECLARE v_now DATETIME;
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NOT (OLD.consultation_status <=> NEW.consultation_status) THEN
        SET v_now = COALESCE(@sim_biz_time, NEW.completed_at, NEW.confirmed_at, NOW());

        SELECT entry_hash INTO v_prev_hash
          FROM sys_audit_change_log
         ORDER BY audit_id DESC
         LIMIT 1
           FOR UPDATE;
        IF v_not_found = 1 THEN
            SET v_prev_hash = REPEAT('0', 64);
        END IF;

        IF @cdc_actor_desc IS NOT NULL AND TRIM(@cdc_actor_desc) <> '' THEN
            SET v_actor = @cdc_actor_desc;
        ELSEIF NEW.consultation_status IN ('CONFIRMED', 'COMPLETED', 'NO_SHOW') THEN
            SET v_not_found = 0;
            SELECT CONCAT(real_name, '（学业导师）') INTO v_actor
              FROM teacher
             WHERE teacher_id = NEW.mentor_teacher_id;
            IF v_not_found = 1 THEN
                SET v_actor = CONCAT('教师#', NEW.mentor_teacher_id);
            END IF;
        ELSE
            SET v_not_found = 0;
            SELECT CONCAT(real_name, '（约谈状态变更）') INTO v_actor
              FROM student
             WHERE student_id = NEW.student_id;
            IF v_not_found = 1 THEN
                SET v_actor = CONCAT('学生#', NEW.student_id);
            END IF;
        END IF;

        SET v_changed = JSON_ARRAY('consultation_status');
        IF NOT (OLD.confirmed_at <=> NEW.confirmed_at) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'confirmed_at');
        END IF;
        IF NOT (OLD.completed_at <=> NEW.completed_at) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'completed_at');
        END IF;
        IF NOT (OLD.mentor_minutes <=> NEW.mentor_minutes) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'mentor_minutes');
        END IF;
        IF NOT (OLD.follow_up_action <=> NEW.follow_up_action) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'follow_up_action');
        END IF;
        IF NOT (OLD.student_rating <=> NEW.student_rating) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'student_rating');
        END IF;

        SET v_old_json = JSON_OBJECT(
            'consultation_id', OLD.consultation_id,
            'consultation_no', OLD.consultation_no,
            'student_id', OLD.student_id,
            'mentor_teacher_id', OLD.mentor_teacher_id,
            'topic_category', OLD.topic_category,
            'consultation_status', OLD.consultation_status,
            'mentor_minutes', OLD.mentor_minutes,
            'follow_up_action', OLD.follow_up_action,
            'student_rating', OLD.student_rating
        );
        SET v_new_json = JSON_OBJECT(
            'consultation_id', NEW.consultation_id,
            'consultation_no', NEW.consultation_no,
            'student_id', NEW.student_id,
            'mentor_teacher_id', NEW.mentor_teacher_id,
            'topic_category', NEW.topic_category,
            'consultation_status', NEW.consultation_status,
            'mentor_minutes', NEW.mentor_minutes,
            'follow_up_action', NEW.follow_up_action,
            'student_rating', NEW.student_rating
        );

        INSERT INTO sys_audit_change_log (
            table_name, record_pk, operation_type, actor_desc,
            changed_fields, old_row_json, new_row_json,
            prev_hash, entry_hash, created_at
        ) VALUES (
            'mentor_consultation',
            CAST(NEW.consultation_id AS CHAR),
            'UPDATE',
            v_actor,
            v_changed,
            v_old_json,
            v_new_json,
            v_prev_hash,
            SHA2(CONCAT_WS('|', v_prev_hash, 'mentor_consultation', CAST(NEW.consultation_id AS CHAR), 'UPDATE', CAST(v_new_json AS CHAR)), 256),
            v_now
        );
    END IF;
END$$

DELIMITER ;

-- 存储函数（3 个）

SET GLOBAL log_bin_trust_function_creators = 1;

DROP FUNCTION IF EXISTS fn_budget_remaining_quota;
DROP FUNCTION IF EXISTS fn_notice_confirm_rate;
DROP FUNCTION IF EXISTS fn_student_attendance_rate;

DELIMITER $$

CREATE FUNCTION fn_budget_remaining_quota(
    p_budget_id INT
) RETURNS DECIMAL(12,2)
READS SQL DATA
BEGIN
    DECLARE v_remaining DECIMAL(12,2) DEFAULT 0.00;

    SELECT COALESCE(
               MAX(GREATEST(CAST(planned_amount AS DECIMAL(12,2)) - CAST(used_amount AS DECIMAL(12,2)), 0.00)),
               0.00
           )
      INTO v_remaining
      FROM fund_budget
     WHERE budget_id = p_budget_id;

    RETURN v_remaining;
END$$

CREATE FUNCTION fn_notice_confirm_rate(
    p_notice_id INT
) RETURNS DECIMAL(5,2)
READS SQL DATA
BEGIN
    DECLARE v_class_id INT DEFAULT NULL;
    DECLARE v_total_active INT DEFAULT 0;
    DECLARE v_confirmed_cnt INT DEFAULT 0;

    SELECT MAX(class_id) INTO v_class_id
      FROM notice
     WHERE notice_id = p_notice_id;

    IF v_class_id IS NULL THEN
        RETURN 0.00;
    END IF;

    SELECT COUNT(*), COUNT(nr.student_id)
      INTO v_total_active, v_confirmed_cnt
      FROM student s
      LEFT JOIN notice_read nr
        ON nr.notice_id = p_notice_id
       AND nr.student_id = s.student_id
     WHERE s.class_id = v_class_id
       AND s.account_status = 'ACTIVE';

    IF v_total_active = 0 THEN
        RETURN 0.00;
    END IF;

    RETURN LEAST(ROUND(v_confirmed_cnt * 100.0 / v_total_active, 2), 100.00);
END$$

CREATE FUNCTION fn_student_attendance_rate(
    p_student_id INT
) RETURNS DECIMAL(5,2)
READS SQL DATA
BEGIN
    DECLARE v_total INT DEFAULT 0;
    DECLARE v_attended INT DEFAULT 0;

    SELECT
        COUNT(*),
        COUNT(CASE WHEN cr.attendance_status IN ('PRESENT', 'LATE', 'LEAVE') THEN 1 END)
      INTO v_total, v_attended
      FROM activity_registration ar
      JOIN checkin_session cs
        ON cs.activity_id = ar.activity_id
       AND cs.session_status = 'SETTLED'
      LEFT JOIN checkin_record cr
        ON cr.session_id = cs.session_id
       AND cr.student_id = ar.student_id
     WHERE ar.student_id = p_student_id
       AND ar.reg_status = 'REGISTERED';

    IF v_total = 0 THEN
        RETURN 100.00;
    END IF;

    RETURN ROUND(LEAST(100.00, (v_attended / v_total) * 100), 2);
END$$

DELIMITER ;

-- 存储过程（8 个）与定时调度事件（1 个）

DROP PROCEDURE IF EXISTS sp_register_activity_safe;
DROP PROCEDURE IF EXISTS sp_settle_activity_attendance;
DROP PROCEDURE IF EXISTS sp_confirm_fee_payment;
DROP PROCEDURE IF EXISTS sp_student_engagement_ranking;
DROP PROCEDURE IF EXISTS sp_auto_close_expired_activities;
DROP PROCEDURE IF EXISTS sp_promote_waitlist_safe;
DROP PROCEDURE IF EXISTS sp_report_back_leave_safe;
DROP PROCEDURE IF EXISTS sp_cancel_consultation_safe;

DELIMITER $$

CREATE PROCEDURE sp_register_activity_safe(
    IN p_activity_id INT,
    IN p_student_id  INT,
    IN p_remark      VARCHAR(200)
)
BEGIN
    DECLARE v_caller_autocommit INT DEFAULT 1;
    DECLARE v_act_exists INT DEFAULT 0;
    DECLARE v_stu_status VARCHAR(20) DEFAULT NULL;
    DECLARE v_reg_id INT DEFAULT NULL;
    DECLARE v_reg_status VARCHAR(20) DEFAULT NULL;
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE v_biz_time DATETIME;

    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        IF v_caller_autocommit = 1 THEN
            ROLLBACK;
        ELSE
            ROLLBACK TO SAVEPOINT sp_reg_act_guard;
        END IF;
        RESIGNAL;
    END;

    SET v_caller_autocommit = @@autocommit;
    IF v_caller_autocommit = 1 THEN
        START TRANSACTION;
    ELSE
        SAVEPOINT sp_reg_act_guard;
    END IF;

    SET v_biz_time = COALESCE(@sim_biz_time, NOW());

    SELECT COUNT(*) INTO v_act_exists
      FROM activity
     WHERE activity_id = p_activity_id
       FOR UPDATE;

    IF v_act_exists = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '目标班级活动不存在';
    END IF;

    SET v_not_found = 0;
    SELECT account_status INTO v_stu_status
      FROM student
     WHERE student_id = p_student_id
       FOR SHARE;

    IF v_not_found = 1 OR v_stu_status IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '报名学生档案不存在';
    ELSEIF v_stu_status <> 'ACTIVE' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '当前学生账号已停用，无法报名班级活动';
    END IF;

    SET v_not_found = 0;
    SELECT reg_id, reg_status
      INTO v_reg_id, v_reg_status
      FROM activity_registration
     WHERE activity_id = p_activity_id
       AND student_id = p_student_id
     LIMIT 1
       FOR UPDATE;

    IF v_reg_id IS NULL THEN
        INSERT INTO activity_registration (
            activity_id, student_id, reg_status, apply_remark, registered_at
        ) VALUES (
            p_activity_id, p_student_id, 'REGISTERED', p_remark, v_biz_time
        );
    ELSEIF v_reg_status = 'CANCELLED' THEN
        UPDATE activity_registration
           SET reg_status = 'REGISTERED',
               apply_remark = COALESCE(p_remark, apply_remark),
               registered_at = v_biz_time,
               cancelled_at = NULL
         WHERE reg_id = v_reg_id;
    ELSE
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '您已成功报名该活动，请勿重复报名';
    END IF;

    IF v_caller_autocommit = 1 THEN
        COMMIT;
    ELSE
        RELEASE SAVEPOINT sp_reg_act_guard;
    END IF;
END$$

CREATE PROCEDURE sp_settle_activity_attendance(
    IN  p_session_id  INT,
    OUT p_present_cnt INT,
    OUT p_leave_cnt   INT,
    OUT p_absent_cnt  INT
)
BEGIN
    DECLARE v_caller_autocommit INT DEFAULT 1;
    DECLARE v_activity_id INT DEFAULT NULL;
    DECLARE v_session_status VARCHAR(20) DEFAULT NULL;
    DECLARE v_reward_points INT DEFAULT 0;
    DECLARE v_half_points INT DEFAULT 0;
    DECLARE v_locked_students INT DEFAULT 0;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        IF v_caller_autocommit = 1 THEN
            ROLLBACK;
        ELSE
            ROLLBACK TO SAVEPOINT sp_settle_att_guard;
        END IF;
        RESIGNAL;
    END;

    SET v_caller_autocommit = @@autocommit;
    IF v_caller_autocommit = 1 THEN
        START TRANSACTION;
    ELSE
        SAVEPOINT sp_settle_att_guard;
    END IF;

    SELECT cs.activity_id, cs.session_status, a.reward_points
      INTO v_activity_id, v_session_status, v_reward_points
      FROM checkin_session cs
      JOIN activity a ON a.activity_id = cs.activity_id
     WHERE cs.session_id = p_session_id
     LIMIT 1
       FOR UPDATE;

    IF v_activity_id IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '指定的签到场次不存在';
    END IF;

    IF v_session_status = 'SETTLED' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该签到场次已完成考勤与积分结算，请勿重复执行';
    END IF;

    -- CTE 原子批插未签到但有获批请假单的报名学生为 LEAVE
    INSERT INTO checkin_record (
        session_id, student_id, attendance_status, checkin_time, points_awarded, operator_note
    )
    WITH pending_reg AS (
        SELECT ar.student_id
        FROM activity_registration ar
        LEFT JOIN checkin_record cr
            ON cr.session_id = p_session_id
           AND cr.student_id = ar.student_id
        WHERE ar.activity_id = v_activity_id
          AND ar.reg_status = 'REGISTERED'
          AND cr.checkin_id IS NULL
    )
    SELECT
        p_session_id,
        pr.student_id,
        'LEAVE',
        NULL,
        0,
        CONCAT('系统联动获批请假单自动免签（单号：', MAX(lr.leave_no), '）')
    FROM pending_reg pr
    JOIN leave_request lr
        ON lr.student_id = pr.student_id
       AND lr.activity_id = v_activity_id
       AND lr.approval_status IN ('APPROVED', 'REPORTED_BACK')
    GROUP BY pr.student_id
    ORDER BY pr.student_id ASC;

    -- CTE 原子批插其余未签到且无获批请假的报名学生为 ABSENT
    INSERT INTO checkin_record (
        session_id, student_id, attendance_status, checkin_time, points_awarded, operator_note
    )
    WITH pending_reg AS (
        SELECT ar.student_id
        FROM activity_registration ar
        LEFT JOIN checkin_record cr
            ON cr.session_id = p_session_id
           AND cr.student_id = ar.student_id
        WHERE ar.activity_id = v_activity_id
          AND ar.reg_status = 'REGISTERED'
          AND cr.checkin_id IS NULL
    )
    SELECT
        p_session_id,
        pr.student_id,
        'ABSENT',
        NULL,
        0,
        '场次结算时未签到且无获批请假记录，系统自动记为缺勤'
    FROM pending_reg pr
    ORDER BY pr.student_id ASC;

    IF v_reward_points > 0 THEN
        SET v_half_points = GREATEST(FLOOR(v_reward_points / 2), 1);

        -- 按 student_id ASC 确定锁序预锁学生行，消除多场次并发结算交叉死锁
        SELECT COUNT(*)
          INTO v_locked_students
          FROM (
              SELECT /*+ JOIN_ORDER(cr, s) */ s.student_id
                FROM checkin_record cr USE INDEX (uk_sess_stu)
                JOIN student s ON s.student_id = cr.student_id
               WHERE cr.session_id = p_session_id
                 AND cr.attendance_status IN ('PRESENT', 'LATE')
                 AND cr.points_awarded = 0
               ORDER BY s.student_id ASC
                 FOR UPDATE OF s
          ) ordered_lock;

        UPDATE checkin_record cr USE INDEX (uk_sess_stu)
        STRAIGHT_JOIN student s ON s.student_id = cr.student_id
           SET s.activity_points = s.activity_points + IF(cr.attendance_status = 'PRESENT', v_reward_points, v_half_points),
               cr.points_awarded = IF(cr.attendance_status = 'PRESENT', v_reward_points, v_half_points)
         WHERE cr.session_id = p_session_id
           AND cr.attendance_status IN ('PRESENT', 'LATE')
           AND cr.points_awarded = 0;
    END IF;

    UPDATE checkin_session SET session_status = 'SETTLED' WHERE session_id = p_session_id;
    UPDATE activity SET activity_status = 'ENDED' WHERE activity_id = v_activity_id;
    UPDATE activity_waitlist
       SET waitlist_status = 'EXPIRED'
     WHERE activity_id = v_activity_id
       AND waitlist_status = 'WAITING';

    SELECT
        COUNT(CASE WHEN attendance_status IN ('PRESENT', 'LATE') THEN 1 END),
        COUNT(CASE WHEN attendance_status = 'LEAVE' THEN 1 END),
        COUNT(CASE WHEN attendance_status = 'ABSENT' THEN 1 END)
      INTO p_present_cnt, p_leave_cnt, p_absent_cnt
      FROM checkin_record
     WHERE session_id = p_session_id;

    IF v_caller_autocommit = 1 THEN
        COMMIT;
    ELSE
        RELEASE SAVEPOINT sp_settle_att_guard;
    END IF;
END$$

CREATE PROCEDURE sp_confirm_fee_payment(
    IN p_batch_id   INT,
    IN p_student_id INT,
    IN p_channel    VARCHAR(30)
)
BEGIN
    DECLARE v_caller_autocommit INT DEFAULT 1;
    DECLARE v_pay_status VARCHAR(20) DEFAULT NULL;
    DECLARE v_account_id INT;
    DECLARE v_batch_title VARCHAR(120);
    DECLARE v_amount DECIMAL(10,2);
    DECLARE v_target_cnt INT;
    DECLARE v_paid_cnt INT;
    DECLARE v_batch_status VARCHAR(20);
    DECLARE v_stu_name VARCHAR(50);
    DECLARE v_stu_no VARCHAR(20);
    DECLARE v_curr_balance DECIMAL(10,2);
    DECLARE v_new_balance DECIMAL(10,2);
    DECLARE v_channel_used VARCHAR(30);
    DECLARE v_biz_time DATETIME;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        IF v_caller_autocommit = 1 THEN
            ROLLBACK;
        ELSE
            ROLLBACK TO SAVEPOINT sp_fee_pay_guard;
        END IF;
        RESIGNAL;
    END;

    SET v_caller_autocommit = @@autocommit;
    IF v_caller_autocommit = 1 THEN
        START TRANSACTION;
    ELSE
        SAVEPOINT sp_fee_pay_guard;
    END IF;

    SET v_biz_time = COALESCE(@sim_biz_time, NOW());
    SET v_channel_used = COALESCE(NULLIF(TRIM(p_channel), ''), '支付宝班级小荷包');

    SELECT fp.pay_status, fcb.account_id, fcb.batch_title, fcb.amount_per_student,
           fcb.total_target_count, fcb.paid_count, fcb.batch_status,
           s.real_name, s.student_no
      INTO v_pay_status, v_account_id, v_batch_title, v_amount,
           v_target_cnt, v_paid_cnt, v_batch_status,
           v_stu_name, v_stu_no
      FROM fee_payment fp
      JOIN fee_collection_batch fcb ON fcb.batch_id = fp.batch_id
      JOIN student s ON s.student_id = fp.student_id
     WHERE fp.batch_id = p_batch_id
       AND fp.student_id = p_student_id
     LIMIT 1
       FOR UPDATE OF fp, fcb FOR SHARE OF s;

    IF v_pay_status IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '未找到该学生在本收缴批次下的应缴记录';
    ELSEIF v_pay_status = 'PAID' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该学生已完成本批次班费缴纳，请勿重复入账';
    ELSEIF v_batch_status = 'CLOSED' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该班费收缴批次已结清关闭，无法继续记账';
    END IF;

    SELECT current_balance INTO v_curr_balance
      FROM class_fund_account
     WHERE account_id = v_account_id
       FOR UPDATE;

    SET v_new_balance = v_curr_balance + v_amount;

    UPDATE fee_payment
       SET paid_amount = v_amount,
           pay_status = 'PAID',
           pay_channel = v_channel_used,
           paid_at = v_biz_time,
           remark = COALESCE(remark, CONCAT('经生活委员核验通过（', v_channel_used, '）'))
     WHERE batch_id = p_batch_id
       AND student_id = p_student_id;

    UPDATE fee_collection_batch
       SET paid_count = v_paid_cnt + 1,
           batch_status = IF(v_paid_cnt + 1 >= v_target_cnt, 'CLOSED', batch_status)
     WHERE batch_id = p_batch_id;

    UPDATE class_fund_account
       SET current_balance = v_new_balance,
           total_income = total_income + v_amount,
           updated_at = v_biz_time
     WHERE account_id = v_account_id;

    INSERT INTO fund_transaction (
        account_id, trans_no, trans_type, amount, balance_after,
        ref_type, ref_id, counterparty, summary, trans_time
    ) VALUES (
        v_account_id,
        CONCAT('TRX-INC-', DATE_FORMAT(v_biz_time, '%Y%m%d'), '-B', p_batch_id, 'S', LPAD(p_student_id, 3, '0')),
        'INCOME',
        v_amount,
        v_new_balance,
        'FEE_PAYMENT',
        p_student_id,
        CONCAT(v_stu_name, '（', v_stu_no, '）'),
        CONCAT('【班费缴纳】', v_batch_title, ' - ', v_stu_name, '（', v_channel_used, '）'),
        v_biz_time
    );

    IF v_caller_autocommit = 1 THEN
        COMMIT;
    ELSE
        RELEASE SAVEPOINT sp_fee_pay_guard;
    END IF;
END$$

CREATE PROCEDURE sp_student_engagement_ranking(
    IN p_class_id INT
)
BEGIN
    WITH reg_stats AS (
        SELECT ar.student_id, COUNT(*) AS cnt
        FROM activity a
        STRAIGHT_JOIN activity_registration ar ON ar.activity_id = a.activity_id
        WHERE a.class_id = p_class_id
          AND ar.reg_status = 'REGISTERED'
        GROUP BY ar.student_id
    ),
    attend_stats AS (
        SELECT cr.student_id, COUNT(*) AS cnt
        FROM activity a
        STRAIGHT_JOIN checkin_session cs ON cs.activity_id = a.activity_id
        STRAIGHT_JOIN checkin_record cr ON cr.session_id = cs.session_id
        WHERE a.class_id = p_class_id
          AND cr.attendance_status IN ('PRESENT', 'LATE')
        GROUP BY cr.student_id
    ),
    mandatory_notice_cnt AS (
        SELECT COUNT(*) AS total_mandatory
        FROM notice
        WHERE class_id = p_class_id
          AND require_confirm = 1
    ),
    notice_read_stats AS (
        SELECT nr.student_id, COUNT(*) AS cnt
        FROM notice_read nr
        JOIN notice n ON n.notice_id = nr.notice_id
        WHERE n.class_id = p_class_id
          AND n.require_confirm = 1
        GROUP BY nr.student_id
    ),
    vote_stats AS (
        SELECT av.voter_student_id AS student_id, COUNT(*) AS cnt
        FROM award_poll ap
        STRAIGHT_JOIN award_candidate ac ON ac.poll_id = ap.poll_id
        STRAIGHT_JOIN award_vote av ON av.candidate_id = ac.candidate_id
        WHERE ap.class_id = p_class_id
        GROUP BY av.voter_student_id
    ),
    student_metrics AS (
        SELECT
            s.student_id,
            s.student_no,
            s.real_name,
            s.gender,
            s.dorm_room,
            s.political_status,
            COALESCE(cm.position_name, '班级成员') AS position_name,
            s.activity_points,
            COALESCE(rs.cnt, 0) AS registered_activity_count,
            COALESCE(ats.cnt, 0) AS attended_session_count,
            mnc.total_mandatory AS mandatory_notice_total,
            COALESCE(nrs.cnt, 0) AS mandatory_notice_read,
            IF(mnc.total_mandatory = 0, 100.00, COALESCE(nrs.cnt, 0) * 100.0 / mnc.total_mandatory) AS raw_confirm_rate,
            COALESCE(vs.cnt, 0) AS poll_votes_cast
        FROM student s
        CROSS JOIN mandatory_notice_cnt mnc
        LEFT JOIN committee_member cm
            ON cm.student_id = s.student_id
           AND cm.is_active = 1
        LEFT JOIN reg_stats rs ON rs.student_id = s.student_id
        LEFT JOIN attend_stats ats ON ats.student_id = s.student_id
        LEFT JOIN notice_read_stats nrs ON nrs.student_id = s.student_id
        LEFT JOIN vote_stats vs ON vs.student_id = s.student_id
        WHERE s.class_id = p_class_id
          AND s.account_status = 'ACTIVE'
    )
    SELECT
        student_id,
        student_no,
        real_name,
        gender,
        dorm_room,
        political_status,
        position_name,
        activity_points,
        registered_activity_count,
        attended_session_count,
        mandatory_notice_total,
        mandatory_notice_read,
        ROUND(raw_confirm_rate, 2) AS notice_confirm_rate_pct,
        poll_votes_cast,
        ROUND(
            activity_points * 5.0
            + attended_session_count * 6.0
            + raw_confirm_rate * 0.25
            + poll_votes_cast * 3.0,
            2
        ) AS engagement_score,
        DENSE_RANK() OVER (
            ORDER BY
                activity_points DESC,
                attended_session_count DESC,
                mandatory_notice_read DESC,
                poll_votes_cast DESC
        ) AS engagement_rank
    FROM student_metrics
    ORDER BY engagement_rank ASC, student_no ASC;
END$$

CREATE PROCEDURE sp_auto_close_expired_activities(
    OUT p_closed_activities INT,
    OUT p_closed_polls      INT
)
BEGIN
    DECLARE v_now DATETIME;
    SET v_now = COALESCE(@sim_biz_time, NOW());

    UPDATE activity
       SET activity_status = 'ENDED'
     WHERE activity_status IN ('OPEN', 'FULL')
       AND end_time < v_now;
    SET p_closed_activities = ROW_COUNT();

    UPDATE activity_waitlist aw
      JOIN activity a ON a.activity_id = aw.activity_id
       SET aw.waitlist_status = 'EXPIRED'
     WHERE aw.waitlist_status = 'WAITING'
       AND a.activity_status IN ('ENDED', 'CANCELLED');

    UPDATE award_poll
       SET poll_status = 'ENDED'
     WHERE poll_status = 'VOTING'
       AND end_time < v_now;
    SET p_closed_polls = ROW_COUNT();
END$$

CREATE PROCEDURE sp_promote_waitlist_safe(
    IN  p_activity_id          INT,
    OUT p_promoted_student_id  INT,
    OUT p_promoted_waitlist_id INT
)
SQL SECURITY DEFINER
BEGIN
    DECLARE v_caller_autocommit INT DEFAULT 1;
    DECLARE v_act_class_id INT DEFAULT NULL;
    DECLARE v_act_status VARCHAR(20) DEFAULT NULL;
    DECLARE v_max_part INT DEFAULT 0;
    DECLARE v_curr_part INT DEFAULT 0;
    DECLARE v_deadline DATETIME DEFAULT NULL;
    DECLARE v_wl_id INT DEFAULT NULL;
    DECLARE v_wl_stu_id INT DEFAULT NULL;
    DECLARE v_wl_note VARCHAR(200) DEFAULT NULL;
    DECLARE v_reg_id INT DEFAULT NULL;
    DECLARE v_reg_status VARCHAR(20) DEFAULT NULL;
    DECLARE v_biz_time DATETIME;
    DECLARE v_not_found INT DEFAULT 0;

    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        SET @allow_waitlist_promote = NULL;
        IF v_caller_autocommit = 1 THEN
            ROLLBACK;
        ELSE
            ROLLBACK TO SAVEPOINT sp_promote_wl_guard;
        END IF;
        RESIGNAL;
    END;

    SET p_promoted_student_id = NULL;
    SET p_promoted_waitlist_id = NULL;

    SET v_caller_autocommit = @@autocommit;
    IF v_caller_autocommit = 1 THEN
        START TRANSACTION;
    ELSE
        SAVEPOINT sp_promote_wl_guard;
    END IF;

    SET v_biz_time = COALESCE(@sim_biz_time, NOW());

    -- 严格锁序：activity FOR UPDATE
    SELECT class_id, activity_status, max_participants, current_participants, reg_deadline
      INTO v_act_class_id, v_act_status, v_max_part, v_curr_part, v_deadline
      FROM activity
     WHERE activity_id = p_activity_id
       FOR UPDATE;

    IF v_not_found = 1 OR v_act_class_id IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '目标班级活动不存在，无法执行候补递补';
    END IF;

    -- 仅在活动处于 OPEN 且确实存在余位、且未过报名截止时间时执行首位候补递补
    IF v_act_status = 'OPEN' AND v_curr_part < v_max_part AND v_biz_time <= v_deadline THEN
        SET v_not_found = 0;
        SELECT aw.waitlist_id, aw.student_id, aw.queue_note
          INTO v_wl_id, v_wl_stu_id, v_wl_note
          FROM activity_waitlist aw
          JOIN student s ON s.student_id = aw.student_id
         WHERE aw.activity_id = p_activity_id
           AND aw.waitlist_status = 'WAITING'
           AND s.class_id = v_act_class_id
           AND s.account_status = 'ACTIVE'
           AND NOT EXISTS (
               SELECT 1
                 FROM activity_registration ar
                WHERE ar.activity_id = p_activity_id
                  AND ar.student_id = aw.student_id
                  AND ar.reg_status = 'REGISTERED'
           )
         ORDER BY aw.joined_at ASC, aw.waitlist_id ASC
         LIMIT 1
           FOR UPDATE OF aw FOR SHARE OF s;

        IF v_not_found = 0 AND v_wl_id IS NOT NULL THEN
            SET @allow_waitlist_promote = 1;
            UPDATE activity_waitlist
               SET waitlist_status = 'PROMOTED',
                   promoted_at = v_biz_time
             WHERE waitlist_id = v_wl_id;
            SET @allow_waitlist_promote = NULL;

            SET v_not_found = 0;
            SELECT reg_id, reg_status
              INTO v_reg_id, v_reg_status
              FROM activity_registration
             WHERE activity_id = p_activity_id
               AND student_id = v_wl_stu_id
             LIMIT 1
               FOR UPDATE;

            IF v_not_found = 1 OR v_reg_id IS NULL THEN
                INSERT INTO activity_registration (
                    activity_id, student_id, reg_status, apply_remark, registered_at
                ) VALUES (
                    p_activity_id,
                    v_wl_stu_id,
                    'REGISTERED',
                    CONCAT('【候补自动递补】', COALESCE(NULLIF(TRIM(v_wl_note), ''), '按候补队列顺位递补转正')),
                    v_biz_time
                );
            ELSEIF v_reg_status = 'CANCELLED' THEN
                UPDATE activity_registration
                   SET reg_status = 'REGISTERED',
                       apply_remark = CONCAT('【候补自动递补】', COALESCE(NULLIF(TRIM(v_wl_note), ''), apply_remark, '按候补队列顺位递补转正')),
                       registered_at = v_biz_time,
                       cancelled_at = NULL
                 WHERE reg_id = v_reg_id;
            END IF;

            SET p_promoted_student_id = v_wl_stu_id;
            SET p_promoted_waitlist_id = v_wl_id;
        END IF;
    END IF;

    IF v_caller_autocommit = 1 THEN
        COMMIT;
    ELSE
        RELEASE SAVEPOINT sp_promote_wl_guard;
    END IF;
END$$

CREATE PROCEDURE sp_report_back_leave_safe(
    IN p_leave_id    INT,
    IN p_actor_role  VARCHAR(20),
    IN p_actor_id    INT,
    IN p_return_note VARCHAR(200)
)
SQL SECURITY DEFINER
BEGIN
    DECLARE v_caller_autocommit INT DEFAULT 1;
    DECLARE v_role VARCHAR(20);
    DECLARE v_stu_id INT DEFAULT NULL;
    DECLARE v_approval_status VARCHAR(20) DEFAULT NULL;
    DECLARE v_stu_class_id INT DEFAULT NULL;
    DECLARE v_stu_mentor_id INT DEFAULT NULL;
    DECLARE v_teacher_class_id INT DEFAULT NULL;
    DECLARE v_teacher_role VARCHAR(30) DEFAULT NULL;
    DECLARE v_return_channel VARCHAR(20) DEFAULT NULL;
    DECLARE v_return_confirm_by INT DEFAULT NULL;
    DECLARE v_final_note VARCHAR(200) DEFAULT NULL;
    DECLARE v_biz_time DATETIME;
    DECLARE v_not_found INT DEFAULT 0;

    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        IF v_caller_autocommit = 1 THEN
            ROLLBACK;
        ELSE
            ROLLBACK TO SAVEPOINT sp_leave_rb_guard;
        END IF;
        RESIGNAL;
    END;

    SET v_caller_autocommit = @@autocommit;
    IF v_caller_autocommit = 1 THEN
        START TRANSACTION;
    ELSE
        SAVEPOINT sp_leave_rb_guard;
    END IF;

    SET v_biz_time = COALESCE(@sim_biz_time, NOW());
    SET v_role = UPPER(TRIM(COALESCE(p_actor_role, '')));

    SELECT lr.student_id, lr.approval_status, s.class_id, s.mentor_teacher_id
      INTO v_stu_id, v_approval_status, v_stu_class_id, v_stu_mentor_id
      FROM leave_request lr
      JOIN student s ON s.student_id = lr.student_id
     WHERE lr.leave_id = p_leave_id
     LIMIT 1
       FOR UPDATE OF lr FOR SHARE OF s;

    IF v_not_found = 1 OR v_stu_id IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '指定的请假申请单不存在';
    END IF;

    IF v_approval_status <> 'APPROVED' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '仅处于已批准（APPROVED）状态的请假单允许办理返校销假';
    END IF;

    IF v_role = 'STUDENT' THEN
        IF p_actor_id IS NULL OR p_actor_id <> v_stu_id THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '无权代办销假：学生仅可为本人已获批的请假单办理返校销假';
        END IF;
        SET v_return_channel = 'STUDENT_SELF';
        SET v_return_confirm_by = NULL;
        SET v_final_note = COALESCE(NULLIF(TRIM(p_return_note), ''), '学生已按时返校并完成自助销假登记');
    ELSEIF v_role = 'TEACHER' THEN
        SET v_not_found = 0;
        SELECT class_id, role_type
          INTO v_teacher_class_id, v_teacher_role
          FROM teacher
         WHERE teacher_id = p_actor_id
           FOR SHARE;

        IF v_not_found = 1 OR v_teacher_class_id IS NULL THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '核验教师档案不存在，无法办理教师确认销假';
        END IF;

        IF NOT (
            v_teacher_class_id = v_stu_class_id
            OR (v_stu_mentor_id IS NOT NULL AND p_actor_id = v_stu_mentor_id)
            OR v_teacher_role = 'COUNSELOR'
        ) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '无权核验销假：仅本班教师、该生学业导师或辅导员可确认返校销假';
        END IF;

        SET v_return_channel = 'TEACHER_CONFIRM';
        SET v_return_confirm_by = p_actor_id;
        SET v_final_note = COALESCE(NULLIF(TRIM(p_return_note), ''), '教师已核验返校情况并确认销假');
    ELSE
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '非法操作角色：仅请假学生本人（STUDENT）或指导教师（TEACHER）可办理销假';
    END IF;

    UPDATE leave_request
       SET approval_status   = 'REPORTED_BACK',
           report_back_time  = v_biz_time,
           return_confirm_by = v_return_confirm_by,
           return_channel    = v_return_channel,
           return_note       = v_final_note
     WHERE leave_id = p_leave_id;

    IF v_caller_autocommit = 1 THEN
        COMMIT;
    ELSE
        RELEASE SAVEPOINT sp_leave_rb_guard;
    END IF;
END$$

CREATE PROCEDURE sp_cancel_consultation_safe(
    IN p_consultation_id INT,
    IN p_actor_role      VARCHAR(20),
    IN p_actor_id        INT
)
SQL SECURITY DEFINER
BEGIN
    DECLARE v_caller_autocommit INT DEFAULT 1;
    DECLARE v_role VARCHAR(20);
    DECLARE v_stu_id INT DEFAULT NULL;
    DECLARE v_mentor_id INT DEFAULT NULL;
    DECLARE v_status VARCHAR(20) DEFAULT NULL;
    DECLARE v_actor_name VARCHAR(50) DEFAULT NULL;
    DECLARE v_not_found INT DEFAULT 0;

    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        SET @cdc_actor_desc = NULL;
        IF v_caller_autocommit = 1 THEN
            ROLLBACK;
        ELSE
            ROLLBACK TO SAVEPOINT sp_cancel_consult_guard;
        END IF;
        RESIGNAL;
    END;

    SET v_caller_autocommit = @@autocommit;
    IF v_caller_autocommit = 1 THEN
        START TRANSACTION;
    ELSE
        SAVEPOINT sp_cancel_consult_guard;
    END IF;

    SET v_role = UPPER(TRIM(COALESCE(p_actor_role, '')));

    SELECT student_id, mentor_teacher_id, consultation_status
      INTO v_stu_id, v_mentor_id, v_status
      FROM mentor_consultation
     WHERE consultation_id = p_consultation_id
       FOR UPDATE;

    IF v_not_found = 1 OR v_stu_id IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '指定的导师约谈记录不存在';
    END IF;

    IF v_status NOT IN ('REQUESTED', 'CONFIRMED') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '仅待确认（REQUESTED）或已确认（CONFIRMED）的导师约谈允许取消';
    END IF;

    IF v_role = 'STUDENT' AND p_actor_id = v_stu_id THEN
        SET v_not_found = 0;
        SELECT real_name INTO v_actor_name FROM student WHERE student_id = v_stu_id;
        SET @cdc_actor_desc = CONCAT(COALESCE(v_actor_name, CONCAT('学生#', v_stu_id)), '（学生取消约谈）');
    ELSEIF v_role = 'TEACHER' AND p_actor_id = v_mentor_id THEN
        SET v_not_found = 0;
        SELECT real_name INTO v_actor_name FROM teacher WHERE teacher_id = v_mentor_id;
        SET @cdc_actor_desc = CONCAT(COALESCE(v_actor_name, CONCAT('导师#', v_mentor_id)), '（导师取消约谈）');
    ELSE
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '无权取消该导师约谈：仅预约学生本人或对应导师可操作';
    END IF;

    UPDATE mentor_consultation
       SET consultation_status = 'CANCELLED'
     WHERE consultation_id = p_consultation_id;

    SET @cdc_actor_desc = NULL;

    IF v_caller_autocommit = 1 THEN
        COMMIT;
    ELSE
        RELEASE SAVEPOINT sp_cancel_consult_guard;
    END IF;
END$$

DELIMITER ;

DROP EVENT IF EXISTS evt_auto_close_expired_activities;

CREATE EVENT IF NOT EXISTS evt_auto_close_expired_activities
    ON SCHEDULE EVERY 5 MINUTE
    ON COMPLETION PRESERVE
    ENABLE
    COMMENT '每5分钟自动关闭已过结束时间的开放活动与评优投票'
    DO CALL sp_auto_close_expired_activities(@closed_act, @closed_poll);

-- RBAC 角色与列级授权（role_student / role_committee / role_teacher）

DROP ROLE IF EXISTS 'role_student', 'role_committee', 'role_teacher';
CREATE ROLE 'role_student', 'role_committee', 'role_teacher';

-- role_student：只读公开数据、自助提交与敏感列隔离
GRANT SELECT ON class_affairs_db.class_info TO 'role_student';
GRANT SELECT ON class_affairs_db.activity_category TO 'role_student';
GRANT SELECT ON class_affairs_db.activity TO 'role_student';
GRANT SELECT ON class_affairs_db.activity_registration TO 'role_student';
GRANT SELECT ON class_affairs_db.checkin_session TO 'role_student';
GRANT SELECT ON class_affairs_db.checkin_record TO 'role_student';
GRANT SELECT ON class_affairs_db.activity_summary TO 'role_student';
GRANT SELECT ON class_affairs_db.class_fund_account TO 'role_student';
GRANT SELECT ON class_affairs_db.fund_budget TO 'role_student';
GRANT SELECT ON class_affairs_db.fee_collection_batch TO 'role_student';
GRANT SELECT ON class_affairs_db.fee_payment TO 'role_student';
GRANT SELECT ON class_affairs_db.fund_transaction TO 'role_student';
GRANT SELECT ON class_affairs_db.notice TO 'role_student';
GRANT SELECT ON class_affairs_db.notice_read TO 'role_student';
GRANT SELECT ON class_affairs_db.award_poll TO 'role_student';
GRANT SELECT ON class_affairs_db.award_candidate TO 'role_student';
GRANT SELECT ON class_affairs_db.class_announcement TO 'role_student';
GRANT SELECT ON class_affairs_db.activity_waitlist TO 'role_student';
GRANT SELECT ON class_affairs_db.mentor_consultation TO 'role_student';

GRANT SELECT ON class_affairs_db.v_activity_overview TO 'role_student';
GRANT SELECT ON class_affairs_db.v_class_fund_transparency TO 'role_student';
GRANT SELECT ON class_affairs_db.v_award_poll_leaderboard TO 'role_student';

GRANT SELECT (
    student_id, class_id, student_no, real_name, gender, phone, email,
    dorm_room, political_status, activity_points, account_status, avatar_color,
    mentor_teacher_id, mentor_remark, created_at
), UPDATE (
    phone, email, avatar_color
) ON class_affairs_db.student TO 'role_student';

GRANT SELECT (
    teacher_id, class_id, teacher_no, real_name, role_type, title_name,
    phone, email, office_room, research_area, created_at
) ON class_affairs_db.teacher TO 'role_student';

GRANT SELECT, INSERT (
    student_id, activity_id, leave_no, leave_type, start_time, end_time,
    destination, emergency_contact, reason, proof_file_name
), UPDATE (
    report_back_time, return_note
) ON class_affairs_db.leave_request TO 'role_student';

GRANT SELECT, INSERT (
    budget_id, applicant_id, claim_no, claim_title, claim_amount,
    invoice_no, vendor_name, expense_date, claim_reason
) ON class_affairs_db.expense_claim TO 'role_student';

GRANT INSERT ON class_affairs_db.notice_read TO 'role_student';
GRANT INSERT (
    session_id, student_id, attendance_status, checkin_time, operator_note
) ON class_affairs_db.checkin_record TO 'role_student';
GRANT UPDATE (reg_status, cancelled_at) ON class_affairs_db.activity_registration TO 'role_student';
GRANT INSERT (
    activity_id, student_id, queue_note
), UPDATE (
    waitlist_status, queue_note, cancelled_at
) ON class_affairs_db.activity_waitlist TO 'role_student';
GRANT INSERT (
    consultation_no, student_id, mentor_teacher_id, topic_category,
    topic_title, student_agenda, scheduled_start, scheduled_end, meeting_location
), UPDATE (
    student_rating, student_feedback
) ON class_affairs_db.mentor_consultation TO 'role_student';
GRANT INSERT (
    poll_id, student_id, milestone_count, honor_tags, achievement_statement
) ON class_affairs_db.award_candidate TO 'role_student';
GRANT INSERT (
    candidate_id, voter_student_id, voter_comment
) ON class_affairs_db.award_vote TO 'role_student';

GRANT EXECUTE ON FUNCTION class_affairs_db.fn_budget_remaining_quota TO 'role_student';
GRANT EXECUTE ON FUNCTION class_affairs_db.fn_notice_confirm_rate TO 'role_student';
GRANT EXECUTE ON FUNCTION class_affairs_db.fn_student_attendance_rate TO 'role_student';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_register_activity_safe TO 'role_student';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_promote_waitlist_safe TO 'role_student';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_report_back_leave_safe TO 'role_student';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_cancel_consultation_safe TO 'role_student';

-- role_committee：继承 role_student 并扩展班务管理权限（无预算审批列写权）
GRANT 'role_student' TO 'role_committee';

GRANT SELECT ON class_affairs_db.committee_member TO 'role_committee';
GRANT SELECT ON class_affairs_db.v_notice_unread_tracker TO 'role_committee';
GRANT SELECT ON class_affairs_db.sys_audit_change_log TO 'role_committee';

GRANT INSERT, UPDATE, DELETE ON class_affairs_db.activity TO 'role_committee';
GRANT INSERT, UPDATE ON class_affairs_db.checkin_session TO 'role_committee';
GRANT INSERT, UPDATE ON class_affairs_db.activity_summary TO 'role_committee';
GRANT INSERT, UPDATE ON class_affairs_db.fee_collection_batch TO 'role_committee';
GRANT INSERT ON class_affairs_db.fee_payment TO 'role_committee';
GRANT INSERT, UPDATE, DELETE ON class_affairs_db.notice TO 'role_committee';
GRANT INSERT, UPDATE ON class_affairs_db.award_poll TO 'role_committee';
GRANT INSERT, UPDATE, DELETE ON class_affairs_db.class_announcement TO 'role_committee';

GRANT INSERT (
    account_id, applicant_id, term_name, budget_title,
    budget_category, planned_amount, budget_desc
) ON class_affairs_db.fund_budget TO 'role_committee';

GRANT EXECUTE ON FUNCTION class_affairs_db.fn_budget_remaining_quota TO 'role_committee';
GRANT EXECUTE ON FUNCTION class_affairs_db.fn_notice_confirm_rate TO 'role_committee';
GRANT EXECUTE ON FUNCTION class_affairs_db.fn_student_attendance_rate TO 'role_committee';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_settle_activity_attendance TO 'role_committee';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_confirm_fee_payment TO 'role_committee';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_student_engagement_ranking TO 'role_committee';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_auto_close_expired_activities TO 'role_committee';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_promote_waitlist_safe TO 'role_committee';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_report_back_leave_safe TO 'role_committee';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_cancel_consultation_safe TO 'role_committee';

-- role_teacher：全局审计透视与职责分离（SoD）审批列专属写权
GRANT SELECT ON class_affairs_db.class_info TO 'role_teacher';
GRANT SELECT (
    student_id, class_id, student_no, real_name, gender, phone, email,
    dorm_room, political_status, activity_points, account_status, avatar_color,
    mentor_teacher_id, mentor_remark, created_at
) ON class_affairs_db.student TO 'role_teacher';
GRANT SELECT (
    teacher_id, class_id, teacher_no, real_name, role_type, title_name,
    phone, email, office_room, research_area, created_at
) ON class_affairs_db.teacher TO 'role_teacher';
GRANT SELECT ON class_affairs_db.committee_member TO 'role_teacher';
GRANT SELECT ON class_affairs_db.activity_category TO 'role_teacher';
GRANT SELECT ON class_affairs_db.activity TO 'role_teacher';
GRANT SELECT ON class_affairs_db.activity_registration TO 'role_teacher';
GRANT SELECT ON class_affairs_db.activity_waitlist TO 'role_teacher';
GRANT SELECT ON class_affairs_db.checkin_session TO 'role_teacher';
GRANT SELECT ON class_affairs_db.checkin_record TO 'role_teacher';
GRANT SELECT ON class_affairs_db.activity_summary TO 'role_teacher';
GRANT SELECT ON class_affairs_db.class_fund_account TO 'role_teacher';
GRANT SELECT ON class_affairs_db.fund_budget TO 'role_teacher';
GRANT SELECT ON class_affairs_db.fee_collection_batch TO 'role_teacher';
GRANT SELECT ON class_affairs_db.fee_payment TO 'role_teacher';
GRANT SELECT ON class_affairs_db.expense_claim TO 'role_teacher';
GRANT SELECT ON class_affairs_db.fund_transaction TO 'role_teacher';
GRANT SELECT, INSERT, UPDATE, DELETE ON class_affairs_db.notice TO 'role_teacher';
GRANT SELECT ON class_affairs_db.notice_read TO 'role_teacher';
GRANT SELECT ON class_affairs_db.leave_request TO 'role_teacher';
GRANT SELECT ON class_affairs_db.award_poll TO 'role_teacher';
GRANT SELECT ON class_affairs_db.award_candidate TO 'role_teacher';
GRANT SELECT ON class_affairs_db.class_announcement TO 'role_teacher';
GRANT SELECT ON class_affairs_db.mentor_consultation TO 'role_teacher';
GRANT SELECT ON class_affairs_db.sys_audit_change_log TO 'role_teacher';

GRANT SELECT ON class_affairs_db.v_activity_overview TO 'role_teacher';
GRANT SELECT ON class_affairs_db.v_class_fund_transparency TO 'role_teacher';
GRANT SELECT ON class_affairs_db.v_notice_unread_tracker TO 'role_teacher';
GRANT SELECT ON class_affairs_db.v_award_poll_leaderboard TO 'role_teacher';
GRANT SELECT ON class_affairs_db.v_mentor_mentee_overview TO 'role_teacher';

GRANT UPDATE (
    approver_id, approval_status, approval_comment, approved_at
) ON class_affairs_db.fund_budget TO 'role_teacher';

GRANT UPDATE (
    auditor_teacher_id, audit_status, audit_opinion, audited_at
) ON class_affairs_db.expense_claim TO 'role_teacher';

GRANT UPDATE (
    reviewer_teacher_id, approval_status, review_comment, reviewed_at,
    report_back_time, return_confirm_by, return_channel, return_note
) ON class_affairs_db.leave_request TO 'role_teacher';

GRANT UPDATE (
    qualify_status, review_remark
) ON class_affairs_db.award_candidate TO 'role_teacher';

GRANT UPDATE (
    consultation_status, meeting_location, mentor_minutes,
    follow_up_action, confirmed_at, completed_at
) ON class_affairs_db.mentor_consultation TO 'role_teacher';

GRANT EXECUTE ON FUNCTION class_affairs_db.fn_budget_remaining_quota TO 'role_teacher';
GRANT EXECUTE ON FUNCTION class_affairs_db.fn_notice_confirm_rate TO 'role_teacher';
GRANT EXECUTE ON FUNCTION class_affairs_db.fn_student_attendance_rate TO 'role_teacher';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_student_engagement_ranking TO 'role_teacher';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_auto_close_expired_activities TO 'role_teacher';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_promote_waitlist_safe TO 'role_teacher';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_report_back_leave_safe TO 'role_teacher';
GRANT EXECUTE ON PROCEDURE class_affairs_db.sp_cancel_consultation_safe TO 'role_teacher';

FLUSH PRIVILEGES;
