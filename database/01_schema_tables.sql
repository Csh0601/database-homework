-- 班级事务与活动管理平台物理模式定义 (MySQL 8.0 / InnoDB / utf8mb4)

SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS class_affairs_db
    DEFAULT CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

USE class_affairs_db;

SET FOREIGN_KEY_CHECKS = 0;

DROP VIEW IF EXISTS v_mentor_mentee_overview;
DROP VIEW IF EXISTS v_award_poll_leaderboard;
DROP VIEW IF EXISTS v_notice_unread_tracker;
DROP VIEW IF EXISTS v_class_fund_transparency;
DROP VIEW IF EXISTS v_activity_overview;

DROP TABLE IF EXISTS mentor_consultation;
DROP TABLE IF EXISTS activity_waitlist;
DROP TABLE IF EXISTS sys_audit_change_log;
DROP TABLE IF EXISTS class_announcement;
DROP TABLE IF EXISTS award_vote;
DROP TABLE IF EXISTS award_candidate;
DROP TABLE IF EXISTS award_poll;
DROP TABLE IF EXISTS leave_request;
DROP TABLE IF EXISTS notice_read;
DROP TABLE IF EXISTS notice;
DROP TABLE IF EXISTS fund_transaction;
DROP TABLE IF EXISTS expense_claim;
DROP TABLE IF EXISTS fee_payment;
DROP TABLE IF EXISTS fee_collection_batch;
DROP TABLE IF EXISTS activity_summary;
DROP TABLE IF EXISTS checkin_record;
DROP TABLE IF EXISTS checkin_session;
DROP TABLE IF EXISTS activity_registration;
DROP TABLE IF EXISTS activity;
DROP TABLE IF EXISTS fund_budget;
DROP TABLE IF EXISTS class_fund_account;
DROP TABLE IF EXISTS activity_category;
DROP TABLE IF EXISTS committee_member;
DROP TABLE IF EXISTS teacher;
DROP TABLE IF EXISTS student;
DROP TABLE IF EXISTS class_info;

SET FOREIGN_KEY_CHECKS = 1;

-- 组织架构与角色权限

CREATE TABLE class_info (
    class_id        INT          NOT NULL AUTO_INCREMENT COMMENT '班级ID',
    class_code      VARCHAR(20)  NOT NULL COMMENT '班级唯一编码',
    class_name      VARCHAR(100) NOT NULL COMMENT '班级全称',
    grade_year      INT          NOT NULL COMMENT '入学年级',
    major_name      VARCHAR(100) NOT NULL COMMENT '专业名称',
    department_name VARCHAR(100) NOT NULL COMMENT '所属学院',
    student_count   INT          NOT NULL DEFAULT 0 COMMENT '在籍学生人数',
    advisor_summary VARCHAR(255) DEFAULT NULL COMMENT '导师与辅导员团队概览',
    created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '建档时间',
    PRIMARY KEY (class_id),
    UNIQUE KEY uk_class_code (class_code),
    CONSTRAINT chk_class_grade_year CHECK (grade_year >= 2000 AND grade_year <= 2100),
    CONSTRAINT chk_class_stu_count CHECK (student_count >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级基础信息表';

CREATE TABLE teacher (
    teacher_id    INT          NOT NULL AUTO_INCREMENT COMMENT '教师ID',
    class_id      INT          NOT NULL COMMENT '主责班级ID',
    teacher_no    VARCHAR(20)  NOT NULL COMMENT '教工号',
    real_name     VARCHAR(50)  NOT NULL COMMENT '姓名',
    password_hash VARCHAR(255) NOT NULL COMMENT '密码哈希（SHA-256或PBKDF2-SHA256）',
    role_type     ENUM('HEAD_TEACHER','COUNSELOR','ACADEMIC_ADVISOR') NOT NULL COMMENT '职责类型：HEAD_TEACHER班主任/COUNSELOR辅导员/ACADEMIC_ADVISOR学业导师',
    title_name    VARCHAR(60)  NOT NULL COMMENT '职称头衔',
    phone         VARCHAR(20)  NOT NULL COMMENT '办公电话',
    email         VARCHAR(100) NOT NULL COMMENT '官方邮箱',
    office_room   VARCHAR(80)  NOT NULL COMMENT '办公地点',
    research_area VARCHAR(200) DEFAULT NULL COMMENT '研究方向或分工',
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (teacher_id),
    UNIQUE KEY uk_teacher_no (teacher_no),
    CONSTRAINT fk_teacher_class FOREIGN KEY (class_id)
        REFERENCES class_info (class_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='指导教师、辅导员与学业导师表';

CREATE TABLE student (
    student_id        INT          NOT NULL AUTO_INCREMENT COMMENT '学生ID',
    class_id          INT          NOT NULL COMMENT '所属班级ID',
    student_no        VARCHAR(20)  NOT NULL COMMENT '学号',
    real_name         VARCHAR(50)  NOT NULL COMMENT '姓名',
    password_hash     VARCHAR(255) NOT NULL COMMENT '密码哈希（SHA-256或PBKDF2-SHA256）',
    gender            ENUM('M','F') NOT NULL COMMENT '性别：M男/F女',
    phone             VARCHAR(20)  NOT NULL COMMENT '手机号',
    email             VARCHAR(100) NOT NULL COMMENT '校园邮箱',
    dorm_room         VARCHAR(50)  NOT NULL COMMENT '宿舍房间号',
    political_status  VARCHAR(30)  NOT NULL DEFAULT '共青团员' COMMENT '政治面貌',
    activity_points   INT          NOT NULL DEFAULT 0 COMMENT '累计第二课堂活动积分',
    account_status    ENUM('ACTIVE','SUSPENDED') NOT NULL DEFAULT 'ACTIVE' COMMENT '账户状态：ACTIVE正常/SUSPENDED冻结',
    avatar_color      VARCHAR(20)  NOT NULL DEFAULT '#1E40AF' COMMENT '头像主题色HEX',
    mentor_teacher_id INT          DEFAULT NULL COMMENT '本科生学业导师ID',
    mentor_remark     VARCHAR(100) DEFAULT NULL COMMENT '导师分配备注',
    created_at        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (student_id),
    UNIQUE KEY uk_student_no (student_no),
    KEY idx_student_mentor_status_class_pts (mentor_teacher_id, account_status, class_id, activity_points DESC),
    CONSTRAINT fk_student_class FOREIGN KEY (class_id)
        REFERENCES class_info (class_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_student_mentor FOREIGN KEY (mentor_teacher_id)
        REFERENCES teacher (teacher_id) ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT chk_student_activity_points CHECK (activity_points >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生学籍、导师配对与账户表';

CREATE TABLE committee_member (
    committee_id   INT          NOT NULL AUTO_INCREMENT COMMENT '班委任职ID',
    student_id     INT          NOT NULL COMMENT '关联学生ID（1:1）',
    position_name  VARCHAR(50)  NOT NULL COMMENT '班委职务名称',
    perm_scope     ENUM('ALL','FINANCE','ACTIVITY','ACADEMIC','PUBLICITY') NOT NULL COMMENT '权限范围：ALL全权/FINANCE财务/ACTIVITY文体/ACADEMIC学风/PUBLICITY宣传',
    term_name      VARCHAR(40)  NOT NULL COMMENT '任职届次',
    appointed_date DATE         NOT NULL COMMENT '任命日期',
    duty_desc      VARCHAR(255) NOT NULL COMMENT '岗位职责',
    is_active      TINYINT(1)   NOT NULL DEFAULT 1 COMMENT '是否在任：1在任/0卸任',
    PRIMARY KEY (committee_id),
    UNIQUE KEY uk_committee_student (student_id),
    CONSTRAINT fk_committee_student FOREIGN KEY (student_id)
        REFERENCES student (student_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_committee_active CHECK (is_active IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班委任职与权限分工表';

-- 活动分类、班费专户与专项预算

CREATE TABLE activity_category (
    category_id    INT         NOT NULL AUTO_INCREMENT COMMENT '活动分类ID',
    category_name  VARCHAR(50) NOT NULL COMMENT '分类名称',
    category_code  VARCHAR(30) NOT NULL COMMENT '分类唯一编码',
    default_points INT         NOT NULL DEFAULT 2 COMMENT '默认奖励积分',
    badge_color    VARCHAR(20) NOT NULL DEFAULT '#2563EB' COMMENT '标签配色HEX',
    sort_order     INT         NOT NULL DEFAULT 1 COMMENT '排序优先级',
    PRIMARY KEY (category_id),
    UNIQUE KEY uk_act_category_name (category_name),
    UNIQUE KEY uk_act_category_code (category_code),
    CONSTRAINT chk_act_cat_points CHECK (default_points >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级活动分类字典表';

CREATE TABLE class_fund_account (
    account_id        INT           NOT NULL AUTO_INCREMENT COMMENT '班费总账ID',
    class_id          INT           NOT NULL COMMENT '所属班级ID（1:1）',
    manager_id        INT           NOT NULL COMMENT '主管班委ID',
    account_name      VARCHAR(100)  NOT NULL COMMENT '专户名称',
    bank_or_channel   VARCHAR(100)  NOT NULL COMMENT '资金托管渠道',
    current_balance   DECIMAL(10,2) NOT NULL DEFAULT 0.00 COMMENT '当前可用余额（元）',
    total_income      DECIMAL(10,2) NOT NULL DEFAULT 0.00 COMMENT '累计总收入（元）',
    total_expense     DECIMAL(10,2) NOT NULL DEFAULT 0.00 COMMENT '累计总支出（元）',
    warning_threshold DECIMAL(10,2) NOT NULL DEFAULT 300.00 COMMENT '低水位预警阈值（元）',
    updated_at        DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后变动时间',
    PRIMARY KEY (account_id),
    UNIQUE KEY uk_fund_account_class (class_id),
    CONSTRAINT fk_fund_acc_class FOREIGN KEY (class_id)
        REFERENCES class_info (class_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_fund_acc_manager FOREIGN KEY (manager_id)
        REFERENCES committee_member (committee_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_fund_curr_balance CHECK (current_balance >= 0.00),
    CONSTRAINT chk_fund_total_income CHECK (total_income >= 0.00),
    CONSTRAINT chk_fund_total_expense CHECK (total_expense >= 0.00),
    CONSTRAINT chk_fund_warn_threshold CHECK (warning_threshold >= 0.00),
    CONSTRAINT chk_fund_balance_identity CHECK (current_balance = total_income - total_expense)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级阳光账本总账户表';

CREATE TABLE fund_budget (
    budget_id        INT           NOT NULL AUTO_INCREMENT COMMENT '专项预算ID',
    account_id       INT           NOT NULL COMMENT '关联班费账户ID',
    applicant_id     INT           NOT NULL COMMENT '申报班委ID',
    approver_id      INT           DEFAULT NULL COMMENT '审批教师ID',
    term_name        VARCHAR(40)   NOT NULL COMMENT '所属学年学期',
    budget_title     VARCHAR(120)  NOT NULL COMMENT '预算项目标题',
    budget_category  VARCHAR(50)   NOT NULL COMMENT '预算科目类别',
    planned_amount   DECIMAL(10,2) NOT NULL COMMENT '核定预算总额（元）',
    used_amount      DECIMAL(10,2) NOT NULL DEFAULT 0.00 COMMENT '已核销额度（元）',
    budget_desc      TEXT          NOT NULL COMMENT '预算测算明细',
    approval_status  ENUM('PENDING','APPROVED','REJECTED') NOT NULL DEFAULT 'PENDING' COMMENT '审批状态：PENDING待审/APPROVED批准/REJECTED驳回',
    approval_comment VARCHAR(255)  DEFAULT NULL COMMENT '审批意见',
    approved_at      DATETIME      DEFAULT NULL COMMENT '审批时间',
    created_at       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '申报时间',
    remaining_amount DECIMAL(10,2) GENERATED ALWAYS AS (planned_amount - used_amount) VIRTUAL COMMENT '预算实时余额',
    PRIMARY KEY (budget_id),
    CONSTRAINT fk_budget_account FOREIGN KEY (account_id)
        REFERENCES class_fund_account (account_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_budget_applicant FOREIGN KEY (applicant_id)
        REFERENCES committee_member (committee_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_budget_approver FOREIGN KEY (approver_id)
        REFERENCES teacher (teacher_id) ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT chk_budget_planned_amt CHECK (planned_amount > 0.00),
    CONSTRAINT chk_budget_used_amt CHECK (used_amount >= 0.00 AND used_amount <= planned_amount)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班费专项预算申报与执行表';

-- 班级活动、报名、考勤签到与总结归档

CREATE TABLE activity (
    activity_id          INT          NOT NULL AUTO_INCREMENT COMMENT '活动ID',
    class_id             INT          NOT NULL COMMENT '所属班级ID',
    category_id          INT          NOT NULL COMMENT '活动分类ID',
    publisher_id         INT          NOT NULL COMMENT '发布班委ID',
    budget_id            INT          DEFAULT NULL COMMENT '关联专项预算ID',
    title                VARCHAR(120) NOT NULL COMMENT '活动主标题',
    subtitle             VARCHAR(200) DEFAULT NULL COMMENT '活动副标题',
    location             VARCHAR(150) NOT NULL COMMENT '举办地点',
    start_time           DATETIME     NOT NULL COMMENT '开始时间',
    end_time             DATETIME     NOT NULL COMMENT '结束时间',
    reg_deadline         DATETIME     NOT NULL COMMENT '报名截止时间',
    max_participants     INT          NOT NULL COMMENT '名额上限',
    current_participants INT          NOT NULL DEFAULT 0 COMMENT '当前有效报名人数',
    reward_points        INT          NOT NULL DEFAULT 2 COMMENT '第二课堂奖励积分',
    is_mandatory         TINYINT(1)   NOT NULL DEFAULT 0 COMMENT '是否必修：1必修/0选修',
    activity_status      ENUM('OPEN','FULL','ENDED','CANCELLED') NOT NULL DEFAULT 'OPEN' COMMENT '活动状态：OPEN开放/FULL已满/ENDED结束/CANCELLED取消',
    cover_tag            VARCHAR(40)  DEFAULT NULL COMMENT '前端展示角标',
    description          TEXT         NOT NULL COMMENT '策划方案与议程',
    created_at           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '发布时间',
    remaining_slots      INT          GENERATED ALWAYS AS (max_participants - current_participants) VIRTUAL COMMENT '实时剩余名额',
    PRIMARY KEY (activity_id),
    FULLTEXT KEY ft_activity_search (title, subtitle, location, description) WITH PARSER ngram,
    CONSTRAINT fk_activity_class FOREIGN KEY (class_id)
        REFERENCES class_info (class_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_activity_category FOREIGN KEY (category_id)
        REFERENCES activity_category (category_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_activity_publisher FOREIGN KEY (publisher_id)
        REFERENCES committee_member (committee_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_activity_budget FOREIGN KEY (budget_id)
        REFERENCES fund_budget (budget_id) ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT chk_act_max_participants CHECK (max_participants > 0),
    CONSTRAINT chk_act_curr_participants CHECK (current_participants >= 0 AND current_participants <= max_participants),
    CONSTRAINT chk_act_reward_points CHECK (reward_points >= 0),
    CONSTRAINT chk_act_mandatory_flag CHECK (is_mandatory IN (0, 1)),
    CONSTRAINT chk_act_time_order CHECK (end_time > start_time),
    CONSTRAINT chk_act_deadline_order CHECK (reg_deadline <= end_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级活动主信息表';

CREATE TABLE activity_registration (
    reg_id        INT          NOT NULL AUTO_INCREMENT COMMENT '报名记录ID',
    activity_id   INT          NOT NULL COMMENT '活动ID',
    student_id    INT          NOT NULL COMMENT '学生ID',
    reg_status    ENUM('REGISTERED','CANCELLED') NOT NULL DEFAULT 'REGISTERED' COMMENT '报名状态：REGISTERED有效/CANCELLED退报',
    apply_remark  VARCHAR(200) DEFAULT NULL COMMENT '报名附言',
    registered_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '报名时间',
    cancelled_at  DATETIME     DEFAULT NULL COMMENT '退报时间',
    PRIMARY KEY (reg_id),
    UNIQUE KEY uk_act_stu (activity_id, student_id),
    KEY idx_act_reg_act_status_stu (activity_id, reg_status, student_id),
    CONSTRAINT fk_reg_activity FOREIGN KEY (activity_id)
        REFERENCES activity (activity_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_reg_student FOREIGN KEY (student_id)
        REFERENCES student (student_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级活动学生报名记录表';

CREATE TABLE checkin_session (
    session_id     INT          NOT NULL AUTO_INCREMENT COMMENT '签到场次ID',
    activity_id    INT          NOT NULL COMMENT '关联活动ID',
    creator_id     INT          NOT NULL COMMENT '发起班委ID',
    session_title  VARCHAR(100) NOT NULL COMMENT '场次名称',
    checkin_code   CHAR(6)      NOT NULL COMMENT '6位现场核验口令',
    valid_from     DATETIME     NOT NULL COMMENT '签到开启时间',
    valid_until    DATETIME     NOT NULL COMMENT '签到截止时间',
    checkin_method ENUM('CODE','QR','MANUAL') NOT NULL DEFAULT 'CODE' COMMENT '核验方式：CODE口令/QR二维码/MANUAL人工',
    session_status ENUM('ACTIVE','SETTLED') NOT NULL DEFAULT 'ACTIVE' COMMENT '场次状态：ACTIVE进行中/SETTLED已结算',
    created_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (session_id),
    CONSTRAINT fk_session_activity FOREIGN KEY (activity_id)
        REFERENCES activity (activity_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_session_creator FOREIGN KEY (creator_id)
        REFERENCES committee_member (committee_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_session_valid_window CHECK (valid_until > valid_from)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动考勤签到场次表';

CREATE TABLE checkin_record (
    checkin_id        INT          NOT NULL AUTO_INCREMENT COMMENT '考勤明细ID',
    session_id        INT          NOT NULL COMMENT '签到场次ID',
    student_id        INT          NOT NULL COMMENT '学生ID',
    attendance_status ENUM('PRESENT','LATE','LEAVE','ABSENT') NOT NULL COMMENT '考勤状态：PRESENT出席/LATE迟到/LEAVE请假免签/ABSENT缺勤',
    checkin_time      DATETIME     DEFAULT NULL COMMENT '签到时间',
    points_awarded    INT          NOT NULL DEFAULT 0 COMMENT '实发积分',
    operator_note     VARCHAR(200) DEFAULT NULL COMMENT '考勤核验备注',
    PRIMARY KEY (checkin_id),
    UNIQUE KEY uk_sess_stu (session_id, student_id),
    KEY idx_chkrec_sess_status_stu (session_id, attendance_status, student_id),
    CONSTRAINT fk_chkrec_session FOREIGN KEY (session_id)
        REFERENCES checkin_session (session_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_chkrec_student FOREIGN KEY (student_id)
        REFERENCES student (student_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_chkrec_points CHECK (points_awarded >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动签到与考勤结果明细表';

CREATE TABLE activity_summary (
    summary_id          INT           NOT NULL AUTO_INCREMENT COMMENT '活动总结ID',
    activity_id         INT           NOT NULL COMMENT '关联活动ID（1:1）',
    author_id           INT           NOT NULL COMMENT '执笔班委ID',
    actual_participants INT           NOT NULL COMMENT '实际到场人数',
    attendance_rate     DECIMAL(5,2)  NOT NULL COMMENT '实际出勤率（%）',
    actual_expense      DECIMAL(10,2) NOT NULL DEFAULT 0.00 COMMENT '实际决算支出（元）',
    satisfaction_score  DECIMAL(3,1)  NOT NULL COMMENT '匿名满意度均分（5.0制）',
    highlights          VARCHAR(255)  NOT NULL COMMENT '核心亮点摘要',
    summary_content     TEXT          NOT NULL COMMENT '复盘纪要正文',
    attachment_name     VARCHAR(150)  DEFAULT NULL COMMENT '归档材料文件名',
    published_at        DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '发布时间',
    PRIMARY KEY (summary_id),
    UNIQUE KEY uk_summary_activity (activity_id),
    CONSTRAINT fk_summary_activity FOREIGN KEY (activity_id)
        REFERENCES activity (activity_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_summary_author FOREIGN KEY (author_id)
        REFERENCES committee_member (committee_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_sum_actual_part CHECK (actual_participants >= 0),
    CONSTRAINT chk_sum_attend_rate CHECK (attendance_rate >= 0.00 AND attendance_rate <= 100.00),
    CONSTRAINT chk_sum_actual_exp CHECK (actual_expense >= 0.00),
    CONSTRAINT chk_sum_satisfaction CHECK (satisfaction_score >= 0.0 AND satisfaction_score <= 5.0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级活动复盘总结归档表';

-- 班费收缴、报销审批与只追加资金流水

CREATE TABLE fee_collection_batch (
    batch_id           INT           NOT NULL AUTO_INCREMENT COMMENT '收缴批次ID',
    account_id         INT           NOT NULL COMMENT '入账总账户ID',
    creator_id         INT           NOT NULL COMMENT '发起班委ID',
    batch_title        VARCHAR(120)  NOT NULL COMMENT '批次标题',
    term_name          VARCHAR(40)   NOT NULL COMMENT '所属学年学期',
    amount_per_student DECIMAL(10,2) NOT NULL COMMENT '人均应缴金额（元）',
    total_target_count INT           NOT NULL COMMENT '应缴总人数',
    paid_count         INT           NOT NULL DEFAULT 0 COMMENT '已缴清人数',
    due_date           DATE          NOT NULL COMMENT '缴纳截止日期',
    batch_status       ENUM('COLLECTING','CLOSED') NOT NULL DEFAULT 'COLLECTING' COMMENT '批次状态：COLLECTING收缴中/CLOSED已结清',
    created_at         DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '发起时间',
    PRIMARY KEY (batch_id),
    CONSTRAINT fk_feebatch_account FOREIGN KEY (account_id)
        REFERENCES class_fund_account (account_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_feebatch_creator FOREIGN KEY (creator_id)
        REFERENCES committee_member (committee_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_feebatch_amt CHECK (amount_per_student > 0.00),
    CONSTRAINT chk_feebatch_target CHECK (total_target_count > 0),
    CONSTRAINT chk_feebatch_paid CHECK (paid_count >= 0 AND paid_count <= total_target_count)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班费统一收缴批次表';

CREATE TABLE fee_payment (
    batch_id    INT           NOT NULL COMMENT '收缴批次ID',
    student_id  INT           NOT NULL COMMENT '学生ID',
    paid_amount DECIMAL(10,2) NOT NULL DEFAULT 0.00 COMMENT '实缴金额（元）',
    pay_status  ENUM('UNPAID','PAID') NOT NULL DEFAULT 'UNPAID' COMMENT '缴费状态：UNPAID待缴/PAID已缴',
    pay_channel VARCHAR(30)   DEFAULT NULL COMMENT '缴费渠道',
    paid_at     DATETIME      DEFAULT NULL COMMENT '核验入账时间',
    remark      VARCHAR(200)  DEFAULT NULL COMMENT '凭证或备注',
    PRIMARY KEY (batch_id, student_id),
    KEY idx_fee_payment_batch_status (batch_id, pay_status, student_id),
    CONSTRAINT fk_feepay_batch FOREIGN KEY (batch_id)
        REFERENCES fee_collection_batch (batch_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_feepay_student FOREIGN KEY (student_id)
        REFERENCES student (student_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_feepay_amount CHECK (paid_amount >= 0.00)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生班费缴纳状态与回执明细表';

CREATE TABLE expense_claim (
    claim_id           INT           NOT NULL AUTO_INCREMENT COMMENT '报销单ID',
    budget_id          INT           NOT NULL COMMENT '关联专项预算ID',
    applicant_id       INT           NOT NULL COMMENT '经办学生ID',
    auditor_teacher_id INT           DEFAULT NULL COMMENT '终审教师ID',
    claim_no           VARCHAR(30)   NOT NULL COMMENT '报销单唯一编号',
    claim_title        VARCHAR(120)  NOT NULL COMMENT '报销事项标题',
    claim_amount       DECIMAL(10,2) NOT NULL COMMENT '申请金额（元）',
    invoice_no         VARCHAR(60)   NOT NULL COMMENT '发票或凭证号码',
    vendor_name        VARCHAR(120)  NOT NULL COMMENT '开票商户/收款单位',
    expense_date       DATE          NOT NULL COMMENT '消费发生日期',
    claim_reason       TEXT          NOT NULL COMMENT '采购清单与用途说明',
    audit_status       ENUM('PENDING','APPROVED','REJECTED') NOT NULL DEFAULT 'PENDING' COMMENT '审核状态：PENDING待审/APPROVED已核销/REJECTED驳回',
    audit_opinion      VARCHAR(255)  DEFAULT NULL COMMENT '审核意见',
    audited_at         DATETIME      DEFAULT NULL COMMENT '审批时间',
    created_at         DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '提交时间',
    PRIMARY KEY (claim_id),
    UNIQUE KEY uk_expense_claim_no (claim_no),
    KEY idx_expense_claim_status_created (audit_status, created_at DESC, budget_id),
    FULLTEXT KEY ft_claim_search (claim_title, vendor_name, claim_reason) WITH PARSER ngram,
    CONSTRAINT fk_claim_budget FOREIGN KEY (budget_id)
        REFERENCES fund_budget (budget_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_claim_applicant FOREIGN KEY (applicant_id)
        REFERENCES student (student_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_claim_auditor FOREIGN KEY (auditor_teacher_id)
        REFERENCES teacher (teacher_id) ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT chk_claim_positive_amt CHECK (claim_amount > 0.00)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班费支出报销申请与审批单表';

CREATE TABLE fund_transaction (
    trans_id      INT           NOT NULL AUTO_INCREMENT COMMENT '流水ID',
    account_id    INT           NOT NULL COMMENT '所属班费总账ID',
    trans_no      VARCHAR(40)   NOT NULL COMMENT '唯一审计单号',
    trans_type    ENUM('INCOME','EXPENSE') NOT NULL COMMENT '收支方向：INCOME收入/EXPENSE支出',
    amount        DECIMAL(10,2) NOT NULL COMMENT '发生额（元）',
    balance_after DECIMAL(10,2) NOT NULL COMMENT '入账后结余（元）',
    ref_type      ENUM('OPENING','FEE_PAYMENT','EXPENSE_CLAIM') NOT NULL COMMENT '业务源类型：OPENING期初/FEE_PAYMENT班费/EXPENSE_CLAIM报销',
    ref_id        INT           NOT NULL COMMENT '源业务ID（期初0/班费student_id/报销claim_id）',
    counterparty  VARCHAR(100)  NOT NULL COMMENT '交易对手方',
    summary       VARCHAR(255)  NOT NULL COMMENT '审计摘要',
    trans_time    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '记账时间',
    trans_ym      CHAR(7)       GENERATED ALWAYS AS (DATE_FORMAT(trans_time, '%Y-%m')) STORED COMMENT '交易年月（用于高速月度分组）',
    PRIMARY KEY (trans_id),
    UNIQUE KEY uk_fund_trans_no (trans_no),
    KEY idx_fund_trans_acc_ym_type_amt (account_id, trans_ym, trans_type, amount),
    CONSTRAINT fk_trans_account FOREIGN KEY (account_id)
        REFERENCES class_fund_account (account_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_trans_positive_amt CHECK (amount > 0.00),
    CONSTRAINT chk_trans_nonneg_balance CHECK (balance_after >= 0.00)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='阳光班费收支不可篡改审计流水表';

-- 通知督办、请假销假、民主评优与班级公告

CREATE TABLE notice (
    notice_id              INT          NOT NULL AUTO_INCREMENT COMMENT '通知ID',
    class_id               INT          NOT NULL COMMENT '所属班级ID',
    publisher_committee_id INT          DEFAULT NULL COMMENT '发布班委ID',
    publisher_teacher_id   INT          DEFAULT NULL COMMENT '发布教师ID',
    notice_level           ENUM('NORMAL','IMPORTANT','URGENT') NOT NULL DEFAULT 'NORMAL' COMMENT '紧急等级：NORMAL常规/IMPORTANT重要/URGENT紧急',
    category_tag           VARCHAR(40)  NOT NULL COMMENT '业务标签',
    title                  VARCHAR(150) NOT NULL COMMENT '通知标题',
    content                TEXT         NOT NULL COMMENT '正文内容',
    require_confirm        TINYINT(1)   NOT NULL DEFAULT 1 COMMENT '是否必读回执：1必读/0普通',
    confirm_deadline       DATETIME     DEFAULT NULL COMMENT '确认截止时间',
    is_pinned              TINYINT(1)   NOT NULL DEFAULT 0 COMMENT '是否置顶：1置顶/0常规',
    published_at           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '发布时间',
    PRIMARY KEY (notice_id),
    FULLTEXT KEY ft_notice_search (title, content, category_tag) WITH PARSER ngram,
    CONSTRAINT fk_notice_class FOREIGN KEY (class_id)
        REFERENCES class_info (class_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_notice_pub_committee FOREIGN KEY (publisher_committee_id)
        REFERENCES committee_member (committee_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_notice_pub_teacher FOREIGN KEY (publisher_teacher_id)
        REFERENCES teacher (teacher_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_notice_req_confirm CHECK (require_confirm IN (0, 1)),
    CONSTRAINT chk_notice_is_pinned CHECK (is_pinned IN (0, 1)),
    CONSTRAINT chk_notice_publisher CHECK ((publisher_committee_id IS NOT NULL) <> (publisher_teacher_id IS NOT NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级分级通知与必读督办主表';

CREATE TABLE notice_read (
    notice_id      INT          NOT NULL COMMENT '通知ID',
    student_id     INT          NOT NULL COMMENT '学生ID',
    read_time      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '回执确认时间',
    confirm_remark VARCHAR(150) DEFAULT NULL COMMENT '回执附言',
    device_info    VARCHAR(80)  DEFAULT NULL COMMENT '客户端环境标识',
    PRIMARY KEY (notice_id, student_id),
    CONSTRAINT fk_nread_notice FOREIGN KEY (notice_id)
        REFERENCES notice (notice_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_nread_student FOREIGN KEY (student_id)
        REFERENCES student (student_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生必读通知回执确认记录表';

CREATE TABLE leave_request (
    leave_id            INT          NOT NULL AUTO_INCREMENT COMMENT '请假单ID',
    student_id          INT          NOT NULL COMMENT '申请人学生ID',
    activity_id         INT          DEFAULT NULL COMMENT '关联免签活动ID',
    reviewer_teacher_id INT          DEFAULT NULL COMMENT '审批教师ID',
    leave_no            VARCHAR(30)  NOT NULL COMMENT '请假单唯一编号',
    leave_type          ENUM('SICK','PERSONAL','COMPETITION') NOT NULL COMMENT '请假类型：SICK病假/PERSONAL事假/COMPETITION竞赛科研公假',
    start_time          DATETIME     NOT NULL COMMENT '开始时间',
    end_time            DATETIME     NOT NULL COMMENT '结束时间',
    destination         VARCHAR(100) NOT NULL COMMENT '去向地点',
    emergency_contact   VARCHAR(60)  NOT NULL COMMENT '紧急联系人及电话',
    reason              TEXT         NOT NULL COMMENT '请假事由',
    proof_file_name     VARCHAR(150) DEFAULT NULL COMMENT '佐证附件名',
    approval_status     ENUM('PENDING','APPROVED','REJECTED','REPORTED_BACK') NOT NULL DEFAULT 'PENDING' COMMENT '状态：PENDING待审/APPROVED批准/REJECTED驳回/REPORTED_BACK已销假',
    review_comment      VARCHAR(255) DEFAULT NULL COMMENT '审批批注',
    reviewed_at         DATETIME     DEFAULT NULL COMMENT '审批时间',
    report_back_time    DATETIME     DEFAULT NULL COMMENT '返校销假时间',
    return_confirm_by   INT          DEFAULT NULL COMMENT '返校销假核验确认教师ID',
    return_channel      ENUM('STUDENT_SELF','TEACHER_CONFIRM') DEFAULT NULL COMMENT '销假核销方式',
    return_note         VARCHAR(200) DEFAULT NULL COMMENT '返校销假定位与核验说明',
    created_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '申请提交时间',
    leave_hours         DECIMAL(6,1) GENERATED ALWAYS AS (ROUND(TIMESTAMPDIFF(MINUTE, start_time, end_time) / 60.0, 1)) VIRTUAL COMMENT '请假时长（小时）',
    PRIMARY KEY (leave_id),
    UNIQUE KEY uk_leave_req_no (leave_no),
    FULLTEXT KEY ft_leave_search (destination, reason) WITH PARSER ngram,
    CONSTRAINT fk_leave_student FOREIGN KEY (student_id)
        REFERENCES student (student_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_leave_activity FOREIGN KEY (activity_id)
        REFERENCES activity (activity_id) ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_leave_reviewer FOREIGN KEY (reviewer_teacher_id)
        REFERENCES teacher (teacher_id) ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_leave_return_confirm FOREIGN KEY (return_confirm_by)
        REFERENCES teacher (teacher_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_leave_time_order CHECK (end_time > start_time),
    CONSTRAINT chk_leave_report_back_time CHECK (approval_status <> 'REPORTED_BACK' OR (report_back_time IS NOT NULL AND return_channel IS NOT NULL)),
    CONSTRAINT chk_leave_return_confirm_rule CHECK ((return_confirm_by IS NULL OR approval_status = 'REPORTED_BACK') AND (return_channel <> 'TEACHER_CONFIRM' OR return_confirm_by IS NOT NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生请假审批与返校销假工作流表';

CREATE TABLE award_poll (
    poll_id               INT          NOT NULL AUTO_INCREMENT COMMENT '评优项目ID',
    class_id              INT          NOT NULL COMMENT '所属班级ID',
    creator_id            INT          NOT NULL COMMENT '发起班委ID',
    supervisor_teacher_id INT          DEFAULT NULL COMMENT '监督教师ID',
    poll_title            VARCHAR(120) NOT NULL COMMENT '评优项目名称',
    term_name             VARCHAR(40)  NOT NULL COMMENT '所属学年学期',
    poll_category         VARCHAR(50)  NOT NULL COMMENT '奖项类别',
    award_quota           INT          NOT NULL COMMENT '当选名额数',
    max_votes_per_student INT          NOT NULL COMMENT '单人投票上限',
    is_anonymous          TINYINT(1)   NOT NULL DEFAULT 1 COMMENT '是否匿名：1匿名/0实名',
    description           TEXT         NOT NULL COMMENT '评选标准与规则',
    start_time            DATETIME     NOT NULL COMMENT '投票开始时间',
    end_time              DATETIME     NOT NULL COMMENT '投票截止时间',
    poll_status           ENUM('UPCOMING','VOTING','ENDED') NOT NULL DEFAULT 'VOTING' COMMENT '状态：UPCOMING未开始/VOTING进行中/ENDED已归档',
    PRIMARY KEY (poll_id),
    CONSTRAINT fk_poll_class FOREIGN KEY (class_id)
        REFERENCES class_info (class_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_poll_creator FOREIGN KEY (creator_id)
        REFERENCES committee_member (committee_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_poll_supervisor FOREIGN KEY (supervisor_teacher_id)
        REFERENCES teacher (teacher_id) ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT chk_poll_award_quota CHECK (award_quota > 0),
    CONSTRAINT chk_poll_max_votes CHECK (max_votes_per_student > 0),
    CONSTRAINT chk_poll_anonymous CHECK (is_anonymous IN (0, 1)),
    CONSTRAINT chk_poll_time_order CHECK (end_time > start_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级评优评先民主投票项目表';

CREATE TABLE award_candidate (
    candidate_id          INT          NOT NULL AUTO_INCREMENT COMMENT '候选人记录ID',
    poll_id               INT          NOT NULL COMMENT '所属评优项目ID',
    student_id            INT          NOT NULL COMMENT '候选学生ID',
    milestone_count       INT          NOT NULL DEFAULT 3 COMMENT '代表性竞赛科研与班务实绩项数（0~20）',
    honor_tags            VARCHAR(200) NOT NULL COMMENT '荣誉标签',
    achievement_statement TEXT         NOT NULL COMMENT '竞选陈述与事迹',
    qualify_status        ENUM('PENDING','QUALIFIED','REJECTED') NOT NULL DEFAULT 'PENDING' COMMENT '资格状态：PENDING待审/QUALIFIED有效/REJECTED不符',
    review_remark         VARCHAR(200) DEFAULT NULL COMMENT '资格审查意见',
    vote_count            INT          NOT NULL DEFAULT 0 COMMENT '累计有效得票数',
    applied_at            DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '申报时间',
    PRIMARY KEY (candidate_id),
    UNIQUE KEY uk_poll_stu (poll_id, student_id),
    CONSTRAINT fk_candidate_poll FOREIGN KEY (poll_id)
        REFERENCES award_poll (poll_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_candidate_student FOREIGN KEY (student_id)
        REFERENCES student (student_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_candidate_milestones CHECK (milestone_count >= 0 AND milestone_count <= 20),
    CONSTRAINT chk_candidate_votes CHECK (vote_count >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='评优候选人风采申报与实时得票表';

CREATE TABLE award_vote (
    vote_id          INT          NOT NULL AUTO_INCREMENT COMMENT '选票ID',
    candidate_id     INT          NOT NULL COMMENT '候选人记录ID',
    voter_student_id INT          NOT NULL COMMENT '投票学生ID（唯一性核验，前端匿名）',
    voter_comment    VARCHAR(200) DEFAULT NULL COMMENT '匿名推荐语',
    voted_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '投票时间',
    PRIMARY KEY (vote_id),
    UNIQUE KEY uk_cand_voter (candidate_id, voter_student_id),
    KEY idx_award_vote_voter_cand (voter_student_id, candidate_id),
    CONSTRAINT fk_vote_candidate FOREIGN KEY (candidate_id)
        REFERENCES award_candidate (candidate_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_vote_voter_stu FOREIGN KEY (voter_student_id)
        REFERENCES student (student_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='评优民主投票选票记录表';

CREATE TABLE class_announcement (
    announcement_id     INT          NOT NULL AUTO_INCREMENT COMMENT '公告ID',
    class_id            INT          NOT NULL COMMENT '所属班级ID',
    author_committee_id INT          NOT NULL COMMENT '撰稿班委ID',
    announcement_type   ENUM('RULE','HONOR','PUBLICITY','SUMMARY_BULLETIN') NOT NULL COMMENT '栏目：RULE章程/HONOR喜报/PUBLICITY公示/SUMMARY_BULLETIN简报',
    title               VARCHAR(150) NOT NULL COMMENT '公告标题',
    summary_excerpt     VARCHAR(300) NOT NULL COMMENT '导读摘要',
    content             TEXT         NOT NULL COMMENT '正文内容（Markdown）',
    is_featured         TINYINT(1)   NOT NULL DEFAULT 0 COMMENT '是否头条：1精选/0常规',
    view_count          INT          NOT NULL DEFAULT 0 COMMENT '累计浏览次数',
    published_at        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '发布时间',
    PRIMARY KEY (announcement_id),
    FULLTEXT KEY ft_announce_search (title, summary_excerpt, content) WITH PARSER ngram,
    CONSTRAINT fk_announce_class FOREIGN KEY (class_id)
        REFERENCES class_info (class_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_announce_author FOREIGN KEY (author_committee_id)
        REFERENCES committee_member (committee_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_announce_featured CHECK (is_featured IN (0, 1)),
    CONSTRAINT chk_announce_views CHECK (view_count >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级章程制度、荣誉喜报与工作公示专栏表';

-- 防篡改 JSON CDC 审计哈希链

CREATE TABLE sys_audit_change_log (
    audit_id       BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '审计日志ID',
    table_name     VARCHAR(64)     NOT NULL COMMENT '源业务表名',
    record_pk      VARCHAR(64)     NOT NULL COMMENT '源记录主键',
    operation_type ENUM('INSERT','UPDATE','DELETE') NOT NULL COMMENT 'DML操作类型',
    actor_desc     VARCHAR(100)    NOT NULL DEFAULT 'SYSTEM' COMMENT '操作责任人',
    changed_fields JSON            NOT NULL COMMENT '变更字段名JSON数组',
    old_row_json   JSON            DEFAULT NULL COMMENT '变更前快照JSON',
    new_row_json   JSON            NOT NULL COMMENT '变更后快照JSON',
    prev_hash      CHAR(64)        NOT NULL COMMENT '前驱SHA-256哈希（首条为64个0）',
    entry_hash     CHAR(64)        NOT NULL COMMENT '当前条目SHA-256链式摘要',
    created_at     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '捕获时间',
    PRIMARY KEY (audit_id),
    UNIQUE KEY uk_cdc_entry_hash (entry_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='防篡改JSON CDC变更数据捕获审计哈希链表';

-- 活动满员候补排队与本科生导师一对一约谈闭环（表 25、表 26）

CREATE TABLE activity_waitlist (
    waitlist_id     INT          NOT NULL AUTO_INCREMENT COMMENT '候补排队记录ID',
    activity_id     INT          NOT NULL COMMENT '关联活动ID',
    student_id      INT          NOT NULL COMMENT '候补学生ID',
    waitlist_status ENUM('WAITING','PROMOTED','CANCELLED','EXPIRED') NOT NULL DEFAULT 'WAITING' COMMENT '候补状态：WAITING排队中/PROMOTED已递补转正/CANCELLED主动取消/EXPIRED活动结束失效',
    queue_note      VARCHAR(200) DEFAULT NULL COMMENT '候补意愿说明',
    joined_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '进入候补队列时间',
    promoted_at     DATETIME     DEFAULT NULL COMMENT '自动递补转正时间',
    cancelled_at    DATETIME     DEFAULT NULL COMMENT '主动取消候补时间',
    PRIMARY KEY (waitlist_id),
    UNIQUE KEY uk_waitlist_act_stu (activity_id, student_id),
    KEY idx_waitlist_act_status_join (activity_id, waitlist_status, joined_at ASC, waitlist_id ASC),
    KEY idx_waitlist_stu_status (student_id, waitlist_status),
    CONSTRAINT fk_waitlist_activity FOREIGN KEY (activity_id)
        REFERENCES activity (activity_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_waitlist_student FOREIGN KEY (student_id)
        REFERENCES student (student_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_waitlist_promoted_at CHECK (waitlist_status <> 'PROMOTED' OR promoted_at IS NOT NULL),
    CONSTRAINT chk_waitlist_cancelled_at CHECK (waitlist_status <> 'CANCELLED' OR cancelled_at IS NOT NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级活动满员候补排队与自动递补表';

CREATE TABLE mentor_consultation (
    consultation_id     INT              NOT NULL AUTO_INCREMENT COMMENT '导师约谈记录ID',
    consultation_no     VARCHAR(30)      NOT NULL COMMENT '约谈工单唯一编号',
    student_id          INT              NOT NULL COMMENT '预约学生ID',
    mentor_teacher_id   INT              NOT NULL COMMENT '指导教师/导师ID',
    topic_category      ENUM('ACADEMIC_PLAN','RESEARCH_LAB','COMPETITION','CAREER_GROWTH','CARE_CHECKIN') NOT NULL DEFAULT 'RESEARCH_LAB' COMMENT '约谈主题分类',
    topic_title         VARCHAR(120)     NOT NULL COMMENT '约谈议题标题',
    student_agenda      TEXT             NOT NULL COMMENT '学生预约提纲与待解问题',
    scheduled_start     DATETIME         NOT NULL COMMENT '预约开始时间',
    scheduled_end       DATETIME         NOT NULL COMMENT '预约结束时间',
    meeting_location    VARCHAR(120)     NOT NULL COMMENT '约谈地点或线上会议室',
    consultation_status ENUM('REQUESTED','CONFIRMED','COMPLETED','CANCELLED','NO_SHOW') NOT NULL DEFAULT 'REQUESTED' COMMENT '约谈状态：REQUESTED待确认/CONFIRMED已确认/COMPLETED已完成/CANCELLED已取消/NO_SHOW爽约',
    mentor_minutes      TEXT             DEFAULT NULL COMMENT '导师指导纪要',
    follow_up_action    VARCHAR(255)     DEFAULT NULL COMMENT '后续行动计划与里程碑',
    student_rating      TINYINT UNSIGNED DEFAULT NULL COMMENT '学生满意度评分（1~5）',
    student_feedback    VARCHAR(255)     DEFAULT NULL COMMENT '学生复盘反馈',
    confirmed_at        DATETIME         DEFAULT NULL COMMENT '导师确认时间',
    completed_at        DATETIME         DEFAULT NULL COMMENT '约谈完成归档时间',
    created_at          DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '预约提交时间',
    PRIMARY KEY (consultation_id),
    UNIQUE KEY uk_consult_no (consultation_no),
    KEY idx_consult_mentor_status_time (mentor_teacher_id, consultation_status, scheduled_start DESC),
    KEY idx_consult_stu_time (student_id, scheduled_start DESC),
    CONSTRAINT fk_consult_student FOREIGN KEY (student_id)
        REFERENCES student (student_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_consult_mentor FOREIGN KEY (mentor_teacher_id)
        REFERENCES teacher (teacher_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_consult_time_order CHECK (scheduled_end > scheduled_start),
    CONSTRAINT chk_consult_rating_range CHECK (student_rating IS NULL OR (student_rating BETWEEN 1 AND 5)),
    CONSTRAINT chk_consult_rating_completed CHECK (student_rating IS NULL OR consultation_status = 'COMPLETED'),
    CONSTRAINT chk_consult_minutes_completed CHECK (consultation_status <> 'COMPLETED' OR (mentor_minutes IS NOT NULL AND completed_at IS NOT NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='本科生导师一对一约谈与指导纪要闭环表';

-- 表外高频复合索引与覆盖索引（与表内普通索引合计 27 个；另有 5 个 ngram 全文索引）

CREATE INDEX idx_activity_class_status_time
    ON activity (class_id, activity_status, start_time DESC);

CREATE INDEX idx_activity_status_endtime
    ON activity (activity_status, end_time);

CREATE INDEX idx_fund_trans_acc_time_type
    ON fund_transaction (account_id, trans_time DESC, trans_type);

CREATE INDEX idx_expense_claim_bgt_status
    ON expense_claim (budget_id, audit_status, created_at DESC);

CREATE INDEX idx_notice_class_pin_level_pub
    ON notice (class_id, is_pinned DESC, notice_level, published_at DESC);

CREATE INDEX idx_leave_stu_status_act
    ON leave_request (student_id, approval_status, activity_id);

CREATE INDEX idx_student_class_points_status
    ON student (class_id, account_status, activity_points DESC);

CREATE INDEX idx_cdc_table_time
    ON sys_audit_change_log (table_name, created_at DESC);

-- v12.0 新增高频复合覆盖索引（8 个）

CREATE INDEX idx_act_reg_stu_status_act
    ON activity_registration (student_id, reg_status, activity_id);

CREATE INDEX idx_chkrec_stu_status_sess
    ON checkin_record (student_id, attendance_status, session_id);

CREATE INDEX idx_feepay_stu_status_batch
    ON fee_payment (student_id, pay_status, batch_id);

CREATE INDEX idx_session_act_status_until
    ON checkin_session (activity_id, session_status, valid_until);

CREATE INDEX idx_award_poll_status_endtime
    ON award_poll (poll_status, end_time);

CREATE INDEX idx_award_poll_class_status
    ON award_poll (class_id, poll_status, poll_id DESC);

CREATE INDEX idx_announce_class_feat_pub
    ON class_announcement (class_id, is_featured DESC, published_at DESC);

CREATE INDEX idx_leave_status_created
    ON leave_request (approval_status, created_at DESC, student_id);
