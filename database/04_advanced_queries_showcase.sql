-- 深圳大学人工智能学院（IEEE荣誉班）班级事务与活动管理平台
-- Lab 04 高阶 SQL 验收演示脚本（v12.0：18 条纯只读查询，幂等可重复执行，0 写库操作）
-- 文件位置：database/04_advanced_queries_showcase.sql
-- 目标引擎：MySQL 8.0 / InnoDB / utf8mb4_0900_ai_ci（class_affairs_db）
-- 覆盖考点：多表 INNER/LEFT JOIN、嵌套标量与 IN 子查询、相关 NOT EXISTS 关系除法、
--           GROUP BY WITH ROLLUP + GROUPING()、WITH RECURSIVE 递归日历、多级 CTE、
--           DENSE_RANK/PERCENT_RANK/NTILE/LAG/ROW_NUMBER/滚动窗口帧、LEFT JOIN LATERAL Top-N、
--           UNION ALL 多轨汇聚、JSON_EXTRACT + JSON_TABLE、SHA-256 链式防篡改自检、
--           3 大自定义存储函数协同、活动候补队列顺位与转正转化率、跨三届导师约谈覆盖率与满意度、
--           4 组 EXPLAIN ANALYZE 索引/连接序/LATERAL/FULLTEXT ngram/STORED 生成列覆盖索引 A/B 实测对比

SET NAMES utf8mb4;
USE class_affairs_db;

-- Q01：多表 INNER / LEFT JOIN —— 三届班级综合运行态势全景
-- 考点：INNER JOIN 关联 1:1 专户，LEFT JOIN 关联多域预聚合派生表（避免笛卡尔放大）
SELECT
    ci.class_id,
    ci.class_code,
    ci.class_name,
    ci.grade_year,
    COALESCE(stu_agg.active_students, 0)                      AS active_students,
    COALESCE(cm_agg.active_committee_cnt, 0)                  AS active_committee_cnt,
    COALESCE(stu_agg.avg_activity_points, 0.00)               AS avg_activity_points,
    COALESCE(act_agg.total_activities, 0)                     AS total_activities,
    COALESCE(act_agg.ended_activities, 0)                     AS ended_activities,
    COALESCE(act_agg.open_or_full_activities, 0)              AS open_or_full_activities,
    COALESCE(act_agg.avg_satisfaction, 0.00)                  AS avg_satisfaction_score,
    COALESCE(ntc_agg.mandatory_notices, 0)                    AS mandatory_notices,
    COALESCE(poll_agg.total_polls, 0)                         AS total_polls,
    cfa.total_income                                          AS fund_total_income,
    cfa.total_expense                                         AS fund_total_expense,
    cfa.current_balance                                       AS fund_current_balance,
    IF(cfa.current_balance < cfa.warning_threshold, '低水位预警', '健康运行') AS fund_health_status
FROM class_info ci
INNER JOIN class_fund_account cfa
    ON cfa.class_id = ci.class_id
LEFT JOIN (
    SELECT
        class_id,
        COUNT(*) AS active_students,
        ROUND(AVG(activity_points), 2) AS avg_activity_points
    FROM student
    WHERE account_status = 'ACTIVE'
    GROUP BY class_id
) stu_agg ON stu_agg.class_id = ci.class_id
LEFT JOIN (
    SELECT
        s.class_id,
        COUNT(*) AS active_committee_cnt
    FROM committee_member cm
    INNER JOIN student s ON s.student_id = cm.student_id
    WHERE cm.is_active = 1
    GROUP BY s.class_id
) cm_agg ON cm_agg.class_id = ci.class_id
LEFT JOIN (
    SELECT
        a.class_id,
        COUNT(*) AS total_activities,
        SUM(CASE WHEN a.activity_status = 'ENDED' THEN 1 ELSE 0 END) AS ended_activities,
        SUM(CASE WHEN a.activity_status IN ('OPEN', 'FULL') THEN 1 ELSE 0 END) AS open_or_full_activities,
        ROUND(AVG(asum.satisfaction_score), 2) AS avg_satisfaction
    FROM activity a
    LEFT JOIN activity_summary asum ON asum.activity_id = a.activity_id
    GROUP BY a.class_id
) act_agg ON act_agg.class_id = ci.class_id
LEFT JOIN (
    SELECT
        class_id,
        COUNT(*) AS mandatory_notices
    FROM notice
    WHERE require_confirm = 1
    GROUP BY class_id
) ntc_agg ON ntc_agg.class_id = ci.class_id
LEFT JOIN (
    SELECT
        class_id,
        COUNT(*) AS total_polls
    FROM award_poll
    GROUP BY class_id
) poll_agg ON poll_agg.class_id = ci.class_id
ORDER BY ci.grade_year ASC;

-- Q02：嵌套标量与 IN 子查询 —— 高于本班平均素拓积分的活跃骨干画像
-- 考点：SELECT / WHERE 相关标量子查询 + IN 集合子查询（在任班委或入围评优候选人）
SELECT
    ci.class_code,
    s.student_no,
    s.real_name,
    s.political_status,
    COALESCE(cm.position_name, '评优入围骨干') AS backbone_role,
    s.activity_points,
    (
        SELECT ROUND(AVG(s2.activity_points), 2)
        FROM student s2
        WHERE s2.class_id = s.class_id
          AND s2.account_status = 'ACTIVE'
    ) AS class_avg_points,
    ROUND(
        s.activity_points - (
            SELECT AVG(s3.activity_points)
            FROM student s3
            WHERE s3.class_id = s.class_id
              AND s3.account_status = 'ACTIVE'
        ),
        2
    ) AS points_above_class_avg
FROM student s
INNER JOIN class_info ci
    ON ci.class_id = s.class_id
LEFT JOIN committee_member cm
    ON cm.student_id = s.student_id
   AND cm.is_active = 1
WHERE s.account_status = 'ACTIVE'
  AND s.activity_points > (
      SELECT AVG(s4.activity_points)
      FROM student s4
      WHERE s4.class_id = s.class_id
        AND s4.account_status = 'ACTIVE'
  )
  AND (
      s.student_id IN (
          SELECT cm2.student_id
          FROM committee_member cm2
          WHERE cm2.is_active = 1
      )
      OR s.student_id IN (
          SELECT ac.student_id
          FROM award_candidate ac
          WHERE ac.qualify_status = 'QUALIFIED'
      )
  )
ORDER BY ci.grade_year ASC, s.activity_points DESC, s.student_no ASC;

-- Q03：相关 NOT EXISTS 关系除法 —— 本班全部已结算必修活动全勤且全库零缺勤的模范学生
-- 考点：双重相关 NOT EXISTS 实现关系代数除法（所有必修已结算场次均具有效出勤或免签），叠加零缺勤约束
SELECT
    ci.class_code,
    ci.class_name,
    s.student_no,
    s.real_name,
    s.dorm_room,
    s.activity_points,
    (
        SELECT COUNT(*)
        FROM checkin_record cr_ok
        INNER JOIN checkin_session cs_ok ON cs_ok.session_id = cr_ok.session_id
        WHERE cr_ok.student_id = s.student_id
          AND cs_ok.session_status = 'SETTLED'
          AND cr_ok.attendance_status IN ('PRESENT', 'LATE', 'LEAVE')
    ) AS settled_attended_cnt
FROM student s
INNER JOIN class_info ci
    ON ci.class_id = s.class_id
WHERE s.account_status = 'ACTIVE'
  -- 确保所属班级至少存在 1 场已结算必修活动，避免空集真空成立
  AND EXISTS (
      SELECT 1
      FROM checkin_session cs0
      INNER JOIN activity a0 ON a0.activity_id = cs0.activity_id
      WHERE a0.class_id = s.class_id
        AND a0.is_mandatory = 1
        AND cs0.session_status = 'SETTLED'
  )
  -- 关系除法核心：不存在该生未留下有效出勤或请假免签记录的本班已结算必修活动
  AND NOT EXISTS (
      SELECT 1
      FROM checkin_session cs
      INNER JOIN activity a ON a.activity_id = cs.activity_id
      WHERE a.class_id = s.class_id
        AND a.is_mandatory = 1
        AND cs.session_status = 'SETTLED'
        AND NOT EXISTS (
            SELECT 1
            FROM checkin_record cr
            WHERE cr.session_id = cs.session_id
              AND cr.student_id = s.student_id
              AND cr.attendance_status IN ('PRESENT', 'LATE', 'LEAVE')
        )
  )
  -- 叠加零缺勤约束：在所有已结算活动考勤中从未出现 ABSENT
  AND NOT EXISTS (
      SELECT 1
      FROM checkin_record cr_abs
      INNER JOIN checkin_session cs_abs ON cs_abs.session_id = cr_abs.session_id
      WHERE cr_abs.student_id = s.student_id
        AND cs_abs.session_status = 'SETTLED'
        AND cr_abs.attendance_status = 'ABSENT'
  )
ORDER BY ci.grade_year ASC, s.activity_points DESC, s.student_no ASC;

-- Q04：GROUP BY ... WITH ROLLUP + GROUPING() —— 三届班级 × 活动分类 × 预算执行多维汇总
-- 考点：OLAP 层次汇总与 GROUPING() 维度判别；按预算关联活动数均摊防止跨类重复计入
WITH budget_split AS (
    SELECT
        budget_id,
        COUNT(*) AS linked_act_cnt
    FROM activity
    WHERE budget_id IS NOT NULL
    GROUP BY budget_id
),
act_budget_detail AS (
    SELECT
        ci.class_name,
        ac.category_name,
        a.activity_id,
        a.current_participants,
        COALESCE(asum.actual_expense, 0.00) AS actual_expense,
        COALESCE(fb.planned_amount / NULLIF(bs.linked_act_cnt, 0), 0.00) AS alloc_planned_amt,
        COALESCE(fb.used_amount / NULLIF(bs.linked_act_cnt, 0), 0.00)    AS alloc_used_amt
    FROM activity a
    INNER JOIN class_info ci ON ci.class_id = a.class_id
    INNER JOIN activity_category ac ON ac.category_id = a.category_id
    LEFT JOIN activity_summary asum ON asum.activity_id = a.activity_id
    LEFT JOIN fund_budget fb ON fb.budget_id = a.budget_id AND fb.approval_status = 'APPROVED'
    LEFT JOIN budget_split bs ON bs.budget_id = a.budget_id
)
SELECT
    CASE
        WHEN GROUPING(class_name) = 1 THEN '【全院三届总计】'
        ELSE class_name
    END AS cohort_dim,
    CASE
        WHEN GROUPING(class_name) = 1 AND GROUPING(category_name) = 1 THEN '全部分类合计'
        WHEN GROUPING(category_name) = 1 THEN '本班全部分类小计'
        ELSE category_name
    END AS category_dim,
    COUNT(activity_id)                                     AS activity_cnt,
    SUM(current_participants)                              AS total_reg_person_times,
    ROUND(SUM(alloc_planned_amt), 2)                       AS allocated_budget_planned,
    ROUND(SUM(alloc_used_amt), 2)                          AS allocated_budget_used,
    ROUND(SUM(actual_expense), 2)                          AS summary_actual_expense,
    ROUND(
        CASE
            WHEN SUM(alloc_planned_amt) > 0
            THEN SUM(alloc_used_amt) * 100.0 / SUM(alloc_planned_amt)
            ELSE 0.00
        END,
        2
    ) AS budget_exec_rate_pct
FROM act_budget_detail
GROUP BY class_name, category_name WITH ROLLUP;

-- Q05：WITH RECURSIVE 递归 CTE —— 生成连续自然月历并与资金流水左连接输出零断点现金流
-- 考点：递归 CTE 动态生成起止月历序列 + LEFT JOIN 补零 + 窗口累计结余与环比变动
WITH RECURSIVE tx_bounds AS (
    SELECT
        DATE_FORMAT(MIN(trans_time), '%Y-%m-01') AS min_month,
        DATE_FORMAT(MAX(trans_time), '%Y-%m-01') AS max_month
    FROM fund_transaction
),
month_calendar AS (
    SELECT CAST(min_month AS DATE) AS month_start, CAST(max_month AS DATE) AS max_month
    FROM tx_bounds
    UNION ALL
    SELECT DATE_ADD(month_start, INTERVAL 1 MONTH), max_month
    FROM month_calendar
    WHERE month_start < max_month
),
monthly_cashflow AS (
    SELECT
        DATE_FORMAT(trans_time, '%Y-%m') AS ym,
        COUNT(*) AS tx_cnt,
        ROUND(SUM(CASE WHEN trans_type = 'INCOME'  THEN amount ELSE 0.00 END), 2) AS monthly_income,
        ROUND(SUM(CASE WHEN trans_type = 'EXPENSE' THEN amount ELSE 0.00 END), 2) AS monthly_expense
    FROM fund_transaction
    GROUP BY DATE_FORMAT(trans_time, '%Y-%m')
)
SELECT
    DATE_FORMAT(mc.month_start, '%Y-%m')                                AS stat_month,
    COALESCE(mf.tx_cnt, 0)                                              AS tx_cnt,
    COALESCE(mf.monthly_income, 0.00)                                   AS monthly_income,
    COALESCE(mf.monthly_expense, 0.00)                                  AS monthly_expense,
    ROUND(COALESCE(mf.monthly_income, 0.00) - COALESCE(mf.monthly_expense, 0.00), 2) AS monthly_net_flow,
    ROUND(
        SUM(COALESCE(mf.monthly_income, 0.00) - COALESCE(mf.monthly_expense, 0.00))
            OVER (ORDER BY mc.month_start ASC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW),
        2
    ) AS cumulative_fund_balance,
    ROUND(
        (COALESCE(mf.monthly_income, 0.00) - COALESCE(mf.monthly_expense, 0.00))
        - LAG(COALESCE(mf.monthly_income, 0.00) - COALESCE(mf.monthly_expense, 0.00), 1, 0.00)
            OVER (ORDER BY mc.month_start ASC),
        2
    ) AS mom_net_flow_delta
FROM month_calendar mc
LEFT JOIN monthly_cashflow mf
    ON mf.ym = DATE_FORMAT(mc.month_start, '%Y-%m')
ORDER BY mc.month_start ASC;

-- Q06：多级 CTE + 窗口函数（DENSE_RANK / PERCENT_RANK / NTILE(4)）—— 各届学生活跃度分层队列
-- 考点：多级 CTE 汇聚多表行为指标 + 命名窗口计算并列排名、百分位、四分位分层与积分占比
WITH att_agg AS (
    SELECT
        cr.student_id,
        COUNT(CASE WHEN cr.attendance_status IN ('PRESENT', 'LATE') THEN 1 END) AS attended_cnt
    FROM checkin_record cr
    GROUP BY cr.student_id
),
notice_agg AS (
    SELECT
        nr.student_id,
        COUNT(*) AS confirmed_notice_cnt
    FROM notice_read nr
    GROUP BY nr.student_id
),
vote_agg AS (
    SELECT
        av.voter_student_id AS student_id,
        COUNT(*) AS cast_vote_cnt
    FROM award_vote av
    GROUP BY av.voter_student_id
),
student_engagement AS (
    SELECT
        ci.class_code,
        ci.grade_year,
        s.student_id,
        s.student_no,
        s.real_name,
        s.activity_points,
        COALESCE(a.attended_cnt, 0)         AS attended_cnt,
        COALESCE(n.confirmed_notice_cnt, 0) AS confirmed_notice_cnt,
        COALESCE(v.cast_vote_cnt, 0)        AS cast_vote_cnt,
        ROUND(
            s.activity_points * 5.0
            + COALESCE(a.attended_cnt, 0) * 4.0
            + COALESCE(n.confirmed_notice_cnt, 0) * 1.0
            + COALESCE(v.cast_vote_cnt, 0) * 2.0,
            2
        ) AS composite_index
    FROM student s
    INNER JOIN class_info ci ON ci.class_id = s.class_id
    LEFT JOIN att_agg a ON a.student_id = s.student_id
    LEFT JOIN notice_agg n ON n.student_id = s.student_id
    LEFT JOIN vote_agg v ON v.student_id = s.student_id
    WHERE s.account_status = 'ACTIVE'
),
ranked_cohort AS (
    SELECT
        class_code,
        grade_year,
        student_no,
        real_name,
        activity_points,
        attended_cnt,
        confirmed_notice_cnt,
        cast_vote_cnt,
        composite_index,
        DENSE_RANK() OVER w_cls                                             AS cohort_dense_rank,
        ROUND(PERCENT_RANK() OVER w_cls * 100.0, 2)                         AS cohort_percentile_rank,
        NTILE(4) OVER w_cls                                                 AS activity_quartile,
        ROUND(
            activity_points * 100.0 / NULLIF(SUM(activity_points) OVER (PARTITION BY class_code), 0),
            2
        ) AS class_points_share_pct
    FROM student_engagement
    WINDOW w_cls AS (
        PARTITION BY class_code
        ORDER BY composite_index DESC, activity_points DESC, attended_cnt DESC
    )
),
stratified_sample AS (
    SELECT
        rc.*,
        ROW_NUMBER() OVER (
            PARTITION BY rc.class_code, rc.activity_quartile
            ORDER BY rc.composite_index DESC, rc.student_no ASC
        ) AS quartile_sample_rn
    FROM ranked_cohort rc
)
SELECT
    class_code,
    student_no,
    real_name,
    activity_points,
    attended_cnt,
    confirmed_notice_cnt,
    cast_vote_cnt,
    composite_index,
    cohort_dense_rank,
    cohort_percentile_rank,
    activity_quartile,
    CASE activity_quartile
        WHEN 1 THEN 'Q1 核心领航层'
        WHEN 2 THEN 'Q2 高活跃骨干层'
        WHEN 3 THEN 'Q3 稳健参与层'
        ELSE 'Q4 待激活跟进层'
    END AS tier_label,
    class_points_share_pct
FROM stratified_sample
WHERE quartile_sample_rn <= 3
ORDER BY grade_year ASC, activity_quartile ASC, cohort_dense_rank ASC, student_no ASC;

-- Q07：窗口函数 LAG() + 滚动窗口 SUM() OVER (ROWS BETWEEN ...) —— 资金专户逐笔余额递推对账审计
-- 考点：全量流水逐笔递推核算 calc_running_balance = balance_after（0 偏差）+ 近 5 笔滚动净流量
WITH ledger_audit AS (
    SELECT
        ci.class_code,
        ft.account_id,
        ft.trans_id,
        ft.trans_no,
        ft.trans_time,
        ft.trans_type,
        ft.amount,
        ft.balance_after AS recorded_balance_after,
        COALESCE(LAG(ft.balance_after) OVER w_acc, 0.00) AS prev_recorded_balance,
        ROUND(
            SUM(CASE WHEN ft.trans_type = 'INCOME' THEN ft.amount ELSE -ft.amount END)
                OVER (
                    PARTITION BY ft.account_id
                    ORDER BY ft.trans_id ASC
                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                ),
            2
        ) AS calc_running_balance,
        ROUND(
            SUM(CASE WHEN ft.trans_type = 'INCOME' THEN ft.amount ELSE -ft.amount END)
                OVER (
                    PARTITION BY ft.account_id
                    ORDER BY ft.trans_id ASC
                    ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
                ),
            2
        ) AS rolling_5tx_net_flow,
        COUNT(*) OVER (PARTITION BY ft.account_id) AS account_total_tx,
        ROW_NUMBER() OVER (PARTITION BY ft.account_id ORDER BY ft.trans_id DESC) AS recent_rn
    FROM fund_transaction ft
    INNER JOIN class_fund_account cfa ON cfa.account_id = ft.account_id
    INNER JOIN class_info ci ON ci.class_id = cfa.class_id
    WINDOW w_acc AS (PARTITION BY ft.account_id ORDER BY ft.trans_id ASC)
),
ledger_verified AS (
    SELECT
        la.*,
        ROUND(la.calc_running_balance - la.recorded_balance_after, 2) AS reconcile_diff,
        SUM(CASE WHEN ABS(la.calc_running_balance - la.recorded_balance_after) > 0.001 THEN 1 ELSE 0 END)
            OVER (PARTITION BY la.account_id) AS account_mismatch_cnt
    FROM ledger_audit la
)
SELECT
    class_code,
    trans_id,
    trans_no,
    trans_time,
    trans_type,
    amount,
    prev_recorded_balance,
    recorded_balance_after,
    calc_running_balance,
    reconcile_diff,
    rolling_5tx_net_flow,
    account_total_tx,
    account_mismatch_cnt
FROM ledger_verified
WHERE recent_rn <= 10
ORDER BY account_id ASC, trans_id DESC;

-- Q08：LEFT JOIN LATERAL Top-N 分组查询 —— 每位学业导师名下积分 Top 2 指导学生画像
-- 考点：MySQL 8.0 原生 LATERAL 相关派生表，按外层导师 ID 直接命中复合索引取 Top-2
SELECT
    t.teacher_no,
    t.real_name                       AS mentor_name,
    t.title_name,
    t.office_room,
    COALESCE(cnt_lat.mentee_total, 0) AS total_mentees,
    top_stu.rank_under_mentor,
    top_stu.class_code,
    top_stu.student_no,
    top_stu.student_name,
    top_stu.activity_points,
    top_stu.mentor_remark
FROM teacher t
LEFT JOIN LATERAL (
    SELECT COUNT(*) AS mentee_total
    FROM student s_cnt
    WHERE s_cnt.mentor_teacher_id = t.teacher_id
      AND s_cnt.account_status = 'ACTIVE'
) cnt_lat ON TRUE
LEFT JOIN LATERAL (
    SELECT
        ROW_NUMBER() OVER (ORDER BY s.activity_points DESC, s.student_id ASC) AS rank_under_mentor,
        ci.class_code,
        s.student_no,
        s.real_name AS student_name,
        s.activity_points,
        s.mentor_remark
    FROM student s
    INNER JOIN class_info ci ON ci.class_id = s.class_id
    WHERE s.mentor_teacher_id = t.teacher_id
      AND s.account_status = 'ACTIVE'
    ORDER BY s.activity_points DESC, s.student_id ASC
    LIMIT 2
) top_stu ON TRUE
WHERE t.role_type = 'ACADEMIC_ADVISOR'
ORDER BY t.teacher_id ASC, top_stu.rank_under_mentor ASC;

-- Q09：集合运算 UNION ALL + 多轨汇总 —— 班级大事记多轨月度脉冲统计
-- 考点：6 条业务轨迹 UNION ALL 归并，按班级 × 自然月透视多轨活跃脉冲与累计大事数
WITH multi_track_events AS (
    SELECT class_id, DATE_FORMAT(start_time, '%Y-%m') AS event_month, 'ACTIVITY' AS track_type
    FROM activity
    UNION ALL
    SELECT cfa.class_id, DATE_FORMAT(fb.created_at, '%Y-%m') AS event_month, 'BUDGET' AS track_type
    FROM fund_budget fb
    INNER JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
    UNION ALL
    SELECT cfa.class_id, DATE_FORMAT(ec.created_at, '%Y-%m') AS event_month, 'CLAIM' AS track_type
    FROM expense_claim ec
    INNER JOIN fund_budget fb ON fb.budget_id = ec.budget_id
    INNER JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
    UNION ALL
    SELECT class_id, DATE_FORMAT(published_at, '%Y-%m') AS event_month, 'NOTICE' AS track_type
    FROM notice
    UNION ALL
    SELECT class_id, DATE_FORMAT(start_time, '%Y-%m') AS event_month, 'POLL' AS track_type
    FROM award_poll
    UNION ALL
    SELECT class_id, DATE_FORMAT(published_at, '%Y-%m') AS event_month, 'ANNOUNCE' AS track_type
    FROM class_announcement
),
monthly_pulse AS (
    SELECT
        ci.class_code,
        ci.grade_year,
        e.event_month,
        SUM(CASE WHEN e.track_type = 'ACTIVITY' THEN 1 ELSE 0 END) AS activity_cnt,
        SUM(CASE WHEN e.track_type = 'BUDGET'   THEN 1 ELSE 0 END) AS budget_cnt,
        SUM(CASE WHEN e.track_type = 'CLAIM'    THEN 1 ELSE 0 END) AS claim_cnt,
        SUM(CASE WHEN e.track_type = 'NOTICE'   THEN 1 ELSE 0 END) AS notice_cnt,
        SUM(CASE WHEN e.track_type = 'POLL'     THEN 1 ELSE 0 END) AS poll_cnt,
        SUM(CASE WHEN e.track_type = 'ANNOUNCE' THEN 1 ELSE 0 END) AS announce_cnt,
        COUNT(*) AS monthly_total_pulse
    FROM multi_track_events e
    INNER JOIN class_info ci ON ci.class_id = e.class_id
    GROUP BY ci.class_code, ci.grade_year, e.event_month
)
SELECT
    class_code,
    event_month,
    activity_cnt,
    budget_cnt,
    claim_cnt,
    notice_cnt,
    poll_cnt,
    announce_cnt,
    monthly_total_pulse,
    SUM(monthly_total_pulse) OVER (
        PARTITION BY class_code
        ORDER BY event_month ASC
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_class_events
FROM monthly_pulse
ORDER BY grade_year ASC, event_month ASC;

-- Q10：JSON_EXTRACT + JSON_TABLE —— 解析 sys_audit_change_log 提取报销与预算审定差额
-- 考点：JSON_EXTRACT / ->> 解析前后快照金额与终审结论，JSON_TABLE 展开 changed_fields 数组
WITH financial_cdc AS (
    SELECT
        l.audit_id,
        l.table_name,
        l.record_pk,
        l.actor_desc,
        l.created_at,
        CASE l.table_name
            WHEN 'fund_budget'   THEN l.new_row_json ->> '$.budget_title'
            WHEN 'expense_claim' THEN l.new_row_json ->> '$.claim_no'
        END AS biz_ref_label,
        CASE l.table_name
            WHEN 'fund_budget'   THEN l.old_row_json ->> '$.approval_status'
            WHEN 'expense_claim' THEN l.old_row_json ->> '$.audit_status'
        END AS status_before,
        CASE l.table_name
            WHEN 'fund_budget'   THEN l.new_row_json ->> '$.approval_status'
            WHEN 'expense_claim' THEN l.new_row_json ->> '$.audit_status'
        END AS status_after,
        CAST(
            CASE l.table_name
                WHEN 'fund_budget'   THEN JSON_EXTRACT(l.new_row_json, '$.planned_amount')
                WHEN 'expense_claim' THEN JSON_EXTRACT(l.new_row_json, '$.claim_amount')
            END AS DECIMAL(10, 2)
        ) AS requested_amount,
        CAST(
            CASE
                WHEN l.table_name = 'fund_budget'   AND l.new_row_json ->> '$.approval_status' = 'APPROVED'
                    THEN JSON_EXTRACT(l.new_row_json, '$.planned_amount')
                WHEN l.table_name = 'expense_claim' AND l.new_row_json ->> '$.audit_status' = 'APPROVED'
                    THEN JSON_EXTRACT(l.new_row_json, '$.claim_amount')
                ELSE 0.00
            END AS DECIMAL(10, 2)
        ) AS approved_amount,
        COUNT(jt.field_name) AS changed_field_cnt,
        GROUP_CONCAT(jt.field_name ORDER BY jt.field_ord SEPARATOR ', ') AS expanded_changed_fields
    FROM sys_audit_change_log l
    INNER JOIN JSON_TABLE(
        l.changed_fields,
        '$[*]' COLUMNS (
            field_ord  FOR ORDINALITY,
            field_name VARCHAR(64) PATH '$'
        )
    ) jt ON TRUE
    WHERE l.table_name IN ('fund_budget', 'expense_claim')
    GROUP BY
        l.audit_id
)
SELECT
    audit_id,
    table_name,
    record_pk,
    biz_ref_label,
    actor_desc,
    CONCAT(status_before, ' -> ', status_after)          AS status_transition,
    requested_amount,
    approved_amount,
    ROUND(requested_amount - approved_amount, 2)         AS audit_disallowed_diff,
    changed_field_cnt,
    expanded_changed_fields,
    created_at
FROM financial_cdc
ORDER BY audit_disallowed_diff DESC, audit_id DESC
LIMIT 30;

-- Q11：单语句防篡改自检 —— LAG(entry_hash) + SHA2(..., 256) 全库 CDC 哈希链 0 断点校验
-- 考点：与 02_views_triggers_procs.sql 中 5 个 CDC 触发器摘要配方保持一致
WITH cdc_chain_check AS (
    SELECT
        audit_id,
        table_name,
        prev_hash,
        entry_hash,
        COALESCE(
            LAG(entry_hash) OVER (ORDER BY audit_id ASC),
            REPEAT('0', 64)
        ) AS expected_prev_hash,
        SHA2(
            CONCAT_WS(
                '|',
                prev_hash,
                table_name,
                record_pk,
                operation_type,
                CAST(new_row_json AS CHAR)
            ),
            256
        ) AS recomputed_entry_hash
    FROM sys_audit_change_log
)
SELECT
    IF(GROUPING(table_name) = 1, '【全库 CDC 审计链总验】', table_name) AS audit_scope,
    COUNT(*)                                                          AS audited_entries,
    MIN(audit_id)                                                     AS first_audit_id,
    MAX(audit_id)                                                     AS last_audit_id,
    SUM(CASE WHEN prev_hash <> expected_prev_hash THEN 1 ELSE 0 END)  AS broken_prev_links,
    SUM(CASE WHEN entry_hash <> recomputed_entry_hash THEN 1 ELSE 0 END) AS tampered_hash_rows,
    CASE
        WHEN SUM(CASE WHEN prev_hash <> expected_prev_hash OR entry_hash <> recomputed_entry_hash THEN 1 ELSE 0 END) = 0
        THEN 'PASS - 链式哈希0断点'
        ELSE 'ALERT - 检测到链断裂或篡改'
    END AS integrity_verdict
FROM cdc_chain_check
GROUP BY table_name WITH ROLLUP;

-- Q12：3 大存储函数协同调用 —— 预算余量 × 必读确认率 × 学生出勤率联合治理指标看板
-- 考点：同一查询协同调用 fn_budget_remaining_quota / fn_notice_confirm_rate / fn_student_attendance_rate
WITH latest_approved_budget AS (
    SELECT
        cfa.class_id,
        fb.budget_id,
        fb.budget_title,
        fb.planned_amount,
        ROW_NUMBER() OVER (PARTITION BY cfa.class_id ORDER BY fb.approved_at DESC, fb.budget_id DESC) AS rn
    FROM fund_budget fb
    INNER JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
    WHERE fb.approval_status = 'APPROVED'
),
latest_mandatory_notice AS (
    SELECT
        n.class_id,
        n.notice_id,
        n.title AS notice_title,
        ROW_NUMBER() OVER (PARTITION BY n.class_id ORDER BY n.published_at DESC, n.notice_id DESC) AS rn
    FROM notice n
    WHERE n.require_confirm = 1
),
lead_committee AS (
    SELECT
        s.class_id,
        s.student_id,
        s.real_name AS lead_student_name,
        cm.position_name,
        ROW_NUMBER() OVER (PARTITION BY s.class_id ORDER BY s.activity_points DESC, cm.committee_id ASC) AS rn
    FROM committee_member cm
    INNER JOIN student s ON s.student_id = cm.student_id
    WHERE cm.is_active = 1
      AND s.account_status = 'ACTIVE'
)
SELECT
    ci.class_code,
    ci.class_name,
    b.budget_id,
    b.budget_title                                 AS sampled_budget_title,
    b.planned_amount                               AS budget_planned_amt,
    fn_budget_remaining_quota(b.budget_id)         AS fn_budget_remaining_amt,
    n.notice_id,
    n.notice_title                                 AS sampled_notice_title,
    fn_notice_confirm_rate(n.notice_id)            AS fn_notice_confirm_rate_pct,
    lc.lead_student_name,
    lc.position_name,
    fn_student_attendance_rate(lc.student_id)      AS fn_lead_attendance_rate_pct
FROM class_info ci
INNER JOIN latest_approved_budget b  ON b.class_id  = ci.class_id AND b.rn  = 1
INNER JOIN latest_mandatory_notice n ON n.class_id  = ci.class_id AND n.rn  = 1
INNER JOIN lead_committee lc         ON lc.class_id = ci.class_id AND lc.rn = 1
ORDER BY ci.grade_year ASC;

-- Q13：EXPLAIN ANALYZE 实战 A/B 对比 1 —— v_award_poll_leaderboard 条件下推 + 命名窗口 vs 退化对照
-- 考点：对比 [A1 禁用派生条件下推] / [A2 IGNORE INDEX 全表扫] vs [B 视图条件下推 + uk_poll_stu + 命名窗口 w_poll]

-- Q13-A1（对照组：禁用 Derived Condition Pushdown，被迫物化并排序全库所有评优候选人）
EXPLAIN ANALYZE
SELECT /*+ NO_DERIVED_CONDITION_PUSHDOWN() */
    poll_id,
    real_name,
    vote_count,
    vote_rank,
    is_within_quota
FROM v_award_poll_leaderboard
WHERE poll_id = 2;

-- Q13-A2（对照组：IGNORE INDEX(uk_poll_stu) 退化为全表扫描 award_candidate）
EXPLAIN ANALYZE
SELECT
    ac.poll_id,
    s.real_name,
    ac.vote_count,
    RANK() OVER (
        PARTITION BY ac.poll_id
        ORDER BY ac.vote_count DESC, s.activity_points DESC, ac.milestone_count DESC
    ) AS vote_rank
FROM award_candidate ac IGNORE INDEX (uk_poll_stu)
INNER JOIN award_poll ap ON ap.poll_id = ac.poll_id
INNER JOIN student s ON s.student_id = ac.student_id
WHERE ac.poll_id = 2;

-- Q13-B（优化组：触发 Derived Condition Pushdown + uk_poll_stu 精准定位 + 命名窗口 w_poll 单次排序）
EXPLAIN ANALYZE
SELECT
    poll_id,
    real_name,
    vote_count,
    vote_rank,
    is_within_quota
FROM v_award_poll_leaderboard
WHERE poll_id = 2;

-- Q14：EXPLAIN ANALYZE 实战 A/B 对比 2 —— 评优选票 STRAIGHT_JOIN 与资金流水覆盖索引排序
-- 考点：[1A 大表 award_vote 驱动] vs [1B 小表 award_candidate STRAIGHT_JOIN 驱动]；
--       [2A trans_id DESC 触发 filesort] vs [2B trans_time DESC 命中 idx_fund_trans_acc_time_type 覆盖零排序]

-- Q14-1A（对照组：大表 award_vote 驱动，全扫全部选票索引并逐行回探 award_candidate）
EXPLAIN ANALYZE
SELECT /*+ JOIN_ORDER(av, ac) */
    ac.poll_id,
    av.voter_student_id,
    COUNT(*) AS ballot_count
FROM award_vote av
INNER JOIN award_candidate ac ON ac.candidate_id = av.candidate_id
WHERE ac.poll_id = 2
GROUP BY ac.poll_id, av.voter_student_id;

-- Q14-1B（优化组：小表 award_candidate STRAIGHT_JOIN 驱动，仅扫描当前评优候选人及对应选票）
EXPLAIN ANALYZE
SELECT
    ac.poll_id,
    av.voter_student_id,
    COUNT(*) AS ballot_count
FROM award_candidate ac
STRAIGHT_JOIN award_vote av ON av.candidate_id = ac.candidate_id
WHERE ac.poll_id = 2
GROUP BY ac.poll_id, av.voter_student_id;

-- Q14-2A（对照组：ORDER BY trans_id DESC 无法复用 (account_id, trans_time DESC, trans_type)，触发 filesort）
EXPLAIN ANALYZE
SELECT
    trans_id,
    trans_no,
    trans_type,
    amount,
    balance_after,
    trans_time
FROM fund_transaction
WHERE account_id = 1
ORDER BY trans_id DESC
LIMIT 20;

-- Q14-2B（优化组：ORDER BY trans_time DESC 顺序命中 idx_fund_trans_acc_time_type，0 filesort + 覆盖投影）
EXPLAIN ANALYZE
SELECT
    account_id,
    trans_time,
    trans_type
FROM fund_transaction
WHERE account_id = 1
ORDER BY trans_time DESC
LIMIT 20;

-- Q15：EXPLAIN ANALYZE 实战 A/B 对比 3 —— 三届跨学期复合索引 vs 全表扫描（v_mentor_mentee_overview LATERAL+NO_BNL 与覆盖检索）
-- 考点：[1A 忽略复合索引全表扫描 + 5 路全库物化分组] vs [1B v_mentor_mentee_overview LATERAL+NO_BNL 精准探测]；
--       [2A IGNORE INDEX 全表扫描 + filesort] vs [2B idx_student_mentor_status_class_pts 覆盖索引 0 回表 0 排序]

-- Q15-1A（对照组：忽略 idx_student_mentor_status_class_pts 全表扫描 student，并全库物化 5 路明细聚合）
EXPLAIN ANALYZE
SELECT
    s.student_id,
    s.student_no,
    s.real_name AS student_name,
    ci.class_code,
    s.activity_points,
    COALESCE(reg_agg.cnt, 0)           AS registered_activity_cnt,
    COALESCE(att_agg.cnt, 0)           AS attended_session_cnt,
    COALESCE(leave_agg.cnt, 0)         AS pending_leave_cnt,
    COALESCE(unread_notice_agg.cnt, 0) AS unread_required_notice_cnt,
    COALESCE(fee_agg.cnt, 0)           AS unpaid_fee_cnt
FROM student s IGNORE INDEX (idx_student_mentor_status_class_pts)
INNER JOIN class_info ci ON ci.class_id = s.class_id
LEFT JOIN (
    SELECT student_id, COUNT(*) AS cnt
    FROM activity_registration
    WHERE reg_status = 'REGISTERED'
    GROUP BY student_id
) reg_agg ON reg_agg.student_id = s.student_id
LEFT JOIN (
    SELECT student_id, COUNT(*) AS cnt
    FROM checkin_record
    WHERE attendance_status IN ('PRESENT', 'LATE', 'LEAVE')
    GROUP BY student_id
) att_agg ON att_agg.student_id = s.student_id
LEFT JOIN (
    SELECT student_id, COUNT(*) AS cnt
    FROM leave_request
    WHERE approval_status = 'PENDING'
    GROUP BY student_id
) leave_agg ON leave_agg.student_id = s.student_id
LEFT JOIN (
    SELECT s2.student_id, COUNT(*) AS cnt
    FROM student s2
    INNER JOIN notice n ON n.class_id = s2.class_id AND n.require_confirm = 1
    LEFT JOIN notice_read nr ON nr.notice_id = n.notice_id AND nr.student_id = s2.student_id
    WHERE nr.student_id IS NULL
    GROUP BY s2.student_id
) unread_notice_agg ON unread_notice_agg.student_id = s.student_id
LEFT JOIN (
    SELECT student_id, COUNT(*) AS cnt
    FROM fee_payment
    WHERE pay_status = 'UNPAID'
    GROUP BY student_id
) fee_agg ON fee_agg.student_id = s.student_id
WHERE s.mentor_teacher_id = 3
  AND s.account_status = 'ACTIVE'
ORDER BY s.class_id ASC, s.activity_points DESC;

-- Q15-1B（优化组：v_mentor_mentee_overview 视图命中 idx_student_mentor_status_class_pts + JOIN_ORDER/NO_BNL + 5 路 LATERAL 索引探测）
EXPLAIN ANALYZE
SELECT
    student_id,
    student_no,
    student_name,
    class_code,
    activity_points,
    registered_activity_cnt,
    attended_session_cnt,
    pending_leave_cnt,
    unread_required_notice_cnt,
    unpaid_fee_cnt
FROM v_mentor_mentee_overview
WHERE mentor_teacher_id = 3
  AND account_status = 'ACTIVE'
ORDER BY class_id ASC, activity_points DESC;

-- Q15-2A（对照组：IGNORE INDEX(idx_student_mentor_status_class_pts) 强制全表扫描 student 并触发 filesort）
EXPLAIN ANALYZE
SELECT
    mentor_teacher_id,
    account_status,
    class_id,
    activity_points,
    student_id
FROM student IGNORE INDEX (idx_student_mentor_status_class_pts)
WHERE mentor_teacher_id = 3
  AND account_status = 'ACTIVE'
ORDER BY class_id ASC, activity_points DESC;

-- Q15-2B（优化组：命中 idx_student_mentor_status_class_pts 复合覆盖索引，Covering index lookup 0 回表 0 排序）
EXPLAIN ANALYZE
SELECT
    mentor_teacher_id,
    account_status,
    class_id,
    activity_points,
    student_id
FROM student
WHERE mentor_teacher_id = 3
  AND account_status = 'ACTIVE'
ORDER BY class_id ASC, activity_points DESC;

-- Q16：活动满员候补队列实时窗口顺位 + 各活动历史候补转正转化率分析（v12.0 新增）
-- 考点：ROW_NUMBER() OVER (PARTITION BY activity_id ORDER BY joined_at ASC, waitlist_id ASC) 实时 FIFO 排位
--       叠加历史候补转正转化率与平均候补等待时长统计

-- Q16-A：当前满员活动在排候补队列实时顺位明细
WITH activity_waitlist_stats AS (
    SELECT
        aw.activity_id,
        COUNT(*) AS total_waitlist_entries,
        SUM(CASE WHEN aw.waitlist_status = 'WAITING'   THEN 1 ELSE 0 END) AS waiting_cnt,
        SUM(CASE WHEN aw.waitlist_status = 'PROMOTED'  THEN 1 ELSE 0 END) AS promoted_cnt,
        SUM(CASE WHEN aw.waitlist_status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled_cnt,
        SUM(CASE WHEN aw.waitlist_status = 'EXPIRED'   THEN 1 ELSE 0 END) AS expired_cnt,
        ROUND(
            SUM(CASE WHEN aw.waitlist_status = 'PROMOTED' THEN 1 ELSE 0 END) * 100.0
            / NULLIF(COUNT(*), 0),
            2
        ) AS overall_promote_rate_pct
    FROM activity_waitlist aw
    GROUP BY aw.activity_id
),
live_waiting_queue AS (
    SELECT
        aw.waitlist_id,
        aw.activity_id,
        aw.student_id,
        aw.joined_at,
        aw.queue_note,
        ROW_NUMBER() OVER (
            PARTITION BY aw.activity_id
            ORDER BY aw.joined_at ASC, aw.waitlist_id ASC
        ) AS queue_position,
        COUNT(*) OVER (PARTITION BY aw.activity_id) AS activity_waiting_total
    FROM activity_waitlist aw
    WHERE aw.waitlist_status = 'WAITING'
)
SELECT
    ci.class_code,
    a.activity_id,
    a.title AS activity_title,
    a.activity_status,
    CONCAT(a.current_participants, '/', a.max_participants) AS capacity_ratio,
    lq.queue_position,
    lq.activity_waiting_total,
    s.student_no,
    s.real_name AS waiting_student,
    lq.joined_at,
    aws.total_waitlist_entries,
    aws.promoted_cnt,
    aws.cancelled_cnt,
    aws.expired_cnt,
    aws.overall_promote_rate_pct
FROM live_waiting_queue lq
INNER JOIN activity a ON a.activity_id = lq.activity_id
INNER JOIN class_info ci ON ci.class_id = a.class_id
INNER JOIN student s ON s.student_id = lq.student_id
INNER JOIN activity_waitlist_stats aws ON aws.activity_id = lq.activity_id
ORDER BY a.activity_id ASC, lq.queue_position ASC;

-- Q16-B：各活动历史候补转正转化率与平均候补等待时长排行
SELECT
    ci.class_code,
    a.activity_id,
    a.title AS activity_title,
    a.activity_status,
    COUNT(aw.waitlist_id) AS total_waitlist_entries,
    SUM(CASE WHEN aw.waitlist_status = 'WAITING'   THEN 1 ELSE 0 END) AS waiting_cnt,
    SUM(CASE WHEN aw.waitlist_status = 'PROMOTED'  THEN 1 ELSE 0 END) AS promoted_cnt,
    SUM(CASE WHEN aw.waitlist_status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled_cnt,
    SUM(CASE WHEN aw.waitlist_status = 'EXPIRED'   THEN 1 ELSE 0 END) AS expired_cnt,
    ROUND(
        SUM(CASE WHEN aw.waitlist_status = 'PROMOTED' THEN 1 ELSE 0 END) * 100.0
        / NULLIF(COUNT(aw.waitlist_id), 0),
        2
    ) AS promote_conversion_rate_pct,
    ROUND(
        AVG(
            CASE
                WHEN aw.waitlist_status = 'PROMOTED' AND aw.promoted_at IS NOT NULL
                THEN TIMESTAMPDIFF(MINUTE, aw.joined_at, aw.promoted_at)
            END
        ),
        1
    ) AS avg_promote_wait_minutes
FROM activity_waitlist aw
INNER JOIN activity a ON a.activity_id = aw.activity_id
INNER JOIN class_info ci ON ci.class_id = a.class_id
GROUP BY ci.class_code, ci.grade_year, a.activity_id, a.title, a.activity_status
ORDER BY promoted_cnt DESC, total_waitlist_entries DESC, a.activity_id ASC
LIMIT 20;

-- Q17：跨三届学业导师一对一指导覆盖率与平均满意度统计（v12.0 新增）
-- 考点：按导师聚合跨 2024/2025/2026 三届名下在籍学生约谈覆盖率、已完结约谈完成率、
--       AVG(student_rating) 满意度均分与 GROUP_CONCAT(DISTINCT ...) 覆盖年级分布
WITH mentor_mentees AS (
    SELECT
        s.mentor_teacher_id,
        COUNT(*) AS total_mentees,
        COUNT(DISTINCT ci.grade_year) AS covered_cohort_cnt,
        GROUP_CONCAT(DISTINCT CONCAT(ci.grade_year, '级') ORDER BY ci.grade_year ASC SEPARATOR ' / ') AS covered_cohorts
    FROM student s
    INNER JOIN class_info ci ON ci.class_id = s.class_id
    WHERE s.mentor_teacher_id IS NOT NULL
      AND s.account_status = 'ACTIVE'
    GROUP BY s.mentor_teacher_id
),
mentor_consult_stats AS (
    SELECT
        mc.mentor_teacher_id,
        COUNT(*) AS total_consultations,
        COUNT(DISTINCT CASE WHEN mc.consultation_status = 'COMPLETED' THEN mc.student_id END) AS completed_mentee_cnt,
        SUM(CASE WHEN mc.consultation_status = 'COMPLETED' THEN 1 ELSE 0 END) AS completed_cnt,
        SUM(CASE WHEN mc.consultation_status IN ('REQUESTED', 'CONFIRMED') THEN 1 ELSE 0 END) AS upcoming_cnt,
        SUM(CASE WHEN mc.consultation_status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled_cnt,
        SUM(CASE WHEN mc.consultation_status = 'NO_SHOW' THEN 1 ELSE 0 END) AS no_show_cnt,
        ROUND(AVG(CASE WHEN mc.consultation_status = 'COMPLETED' THEN mc.student_rating END), 2) AS avg_student_rating,
        COUNT(CASE WHEN mc.consultation_status = 'COMPLETED' AND mc.student_rating IS NOT NULL THEN 1 END) AS rated_cnt
    FROM mentor_consultation mc
    GROUP BY mc.mentor_teacher_id
)
SELECT
    t.teacher_no,
    t.real_name AS mentor_name,
    t.title_name,
    mm.covered_cohort_cnt,
    mm.covered_cohorts,
    mm.total_mentees,
    COALESCE(mcs.total_consultations, 0) AS total_consultations,
    COALESCE(mcs.completed_cnt, 0) AS completed_cnt,
    COALESCE(mcs.upcoming_cnt, 0) AS upcoming_cnt,
    COALESCE(mcs.completed_mentee_cnt, 0) AS covered_mentee_cnt,
    ROUND(
        COALESCE(mcs.completed_mentee_cnt, 0) * 100.0 / NULLIF(mm.total_mentees, 0),
        2
    ) AS mentee_coverage_rate_pct,
    ROUND(
        COALESCE(mcs.completed_cnt, 0) * 100.0
        / NULLIF(COALESCE(mcs.completed_cnt, 0) + COALESCE(mcs.cancelled_cnt, 0) + COALESCE(mcs.no_show_cnt, 0), 0),
        2
    ) AS closed_completion_rate_pct,
    mcs.avg_student_rating,
    COALESCE(mcs.rated_cnt, 0) AS rated_cnt
FROM teacher t
INNER JOIN mentor_mentees mm ON mm.mentor_teacher_id = t.teacher_id
LEFT JOIN mentor_consult_stats mcs ON mcs.mentor_teacher_id = t.teacher_id
WHERE t.role_type = 'ACADEMIC_ADVISOR'
ORDER BY mentee_coverage_rate_pct DESC, avg_student_rating DESC, completed_cnt DESC, t.teacher_id ASC;

-- Q18：EXPLAIN ANALYZE 实战 A/B 对比 4 —— MySQL 8.0 FULLTEXT ngram 与 STORED 生成列覆盖索引（v12.0 新增）
-- 考点：[1A LIKE '%科研%' 无法走 B-Tree 导致全表扫描] vs [1B FULLTEXT ngram 倒排索引 ft_activity_search 精准检索]；
--       [2A DATE_FORMAT(trans_time,'%Y-%m') 全表扫+临时表排序] vs [2B STORED 生成列 trans_ym 覆盖索引 idx_fund_trans_acc_ym_type_amt 月度滚存汇总]

-- Q18-1A（对照组：前后模糊通配 LIKE '%科研%' 退化为全表扫描 activity 全部 135 行）
EXPLAIN ANALYZE
SELECT
    activity_id,
    title,
    location,
    activity_status
FROM activity
WHERE title LIKE '%科研%'
   OR subtitle LIKE '%科研%'
   OR location LIKE '%科研%'
   OR description LIKE '%科研%';

-- Q18-1B（优化组：命中 FULLTEXT ngram 中文倒排索引 ft_activity_search，直达 25 条相关活动并输出相关性评分）
EXPLAIN ANALYZE
SELECT
    activity_id,
    title,
    location,
    activity_status,
    ROUND(
        MATCH(title, subtitle, location, description) AGAINST('科研' IN NATURAL LANGUAGE MODE),
        4
    ) AS ft_relevance
FROM activity
WHERE MATCH(title, subtitle, location, description) AGAINST('科研' IN NATURAL LANGUAGE MODE);

-- Q18-2A（对照组：对 trans_time 套用 DATE_FORMAT() 函数并忽略生成列覆盖索引，被迫全表扫描 863 行 + 临时表分组排序）
EXPLAIN ANALYZE
SELECT
    account_id,
    DATE_FORMAT(trans_time, '%Y-%m') AS ym,
    COUNT(*) AS tx_cnt,
    ROUND(SUM(CASE WHEN trans_type = 'INCOME'  THEN amount ELSE 0.00 END), 2) AS monthly_income,
    ROUND(SUM(CASE WHEN trans_type = 'EXPENSE' THEN amount ELSE 0.00 END), 2) AS monthly_expense,
    ROUND(
        SUM(SUM(CASE WHEN trans_type = 'INCOME' THEN amount ELSE -amount END)) OVER (
            PARTITION BY account_id
            ORDER BY DATE_FORMAT(trans_time, '%Y-%m') ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ),
        2
    ) AS rolling_balance
FROM fund_transaction IGNORE INDEX (idx_fund_trans_acc_ym_type_amt)
WHERE account_id = 1
  AND trans_time >= '2025-01-01 00:00:00'
  AND trans_time <  '2027-01-01 00:00:00'
GROUP BY account_id, DATE_FORMAT(trans_time, '%Y-%m')
ORDER BY ym ASC;

-- Q18-2B（优化组：基于 STORED 生成列 trans_ym 命中 Covering index range scan idx_fund_trans_acc_ym_type_amt 零回表完成月度滚存汇总）
EXPLAIN ANALYZE
WITH ym_type_agg AS (
    SELECT
        account_id,
        trans_ym,
        trans_type,
        COUNT(*) AS tx_cnt,
        SUM(amount) AS type_amt
    FROM fund_transaction
    WHERE account_id = 1
      AND trans_ym BETWEEN '2025-01' AND '2026-12'
    GROUP BY account_id, trans_ym, trans_type
),
monthly_agg AS (
    SELECT
        account_id,
        trans_ym,
        SUM(tx_cnt) AS tx_cnt,
        ROUND(SUM(CASE WHEN trans_type = 'INCOME'  THEN type_amt ELSE 0.00 END), 2) AS monthly_income,
        ROUND(SUM(CASE WHEN trans_type = 'EXPENSE' THEN type_amt ELSE 0.00 END), 2) AS monthly_expense
    FROM ym_type_agg
    GROUP BY account_id, trans_ym
)
SELECT
    account_id,
    trans_ym,
    tx_cnt,
    monthly_income,
    monthly_expense,
    ROUND(
        SUM(monthly_income - monthly_expense) OVER (
            PARTITION BY account_id
            ORDER BY trans_ym ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ),
        2
    ) AS rolling_balance
FROM monthly_agg
ORDER BY trans_ym ASC;
